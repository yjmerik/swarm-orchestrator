#!/usr/bin/env python3
"""
Swarm Watchdog - 监控子任务健康状态，自动重试和降级

用法:
  python3 watchdog.py --config /tmp/swarm_tasks.json --poll-interval 30 --max-retries 2
"""

import argparse
import json
import time
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional


class SwarmWatchdog:
    """监控 Swarm 子任务执行，自动处理超时和失败"""
    
    def __init__(self, config_path: str, poll_interval: int = 30, max_retries: int = 2):
        self.config_path = config_path
        self.poll_interval = poll_interval
        self.max_retries = max_retries
        self.state_path = config_path.replace('.json', '_state.json')
        self.state = self._load_state()
        
    def _load_state(self) -> Dict:
        """加载或初始化状态文件"""
        if Path(self.state_path).exists():
            with open(self.state_path) as f:
                return json.load(f)
        return {
            "swarm_id": datetime.now(timezone.utc).isoformat(),
            "status": "running",
            "subtasks": {},
            "retry_count": {},
            "fallback_used": []
        }
    
    def _save_state(self):
        """保存状态到文件"""
        with open(self.state_path, 'w') as f:
            json.dump(self.state, f, indent=2, ensure_ascii=False)
    
    def _load_tasks(self) -> List[Dict]:
        """加载任务配置"""
        with open(self.config_path) as f:
            data = json.load(f)
            return data.get('subtasks', [])
    
    def _check_subagent_status(self, session_key: str) -> Optional[Dict]:
        """通过 subagents list 检查子任务状态"""
        try:
            # 注意：实际环境中需要通过 OpenClaw 工具调用
            # 这里模拟状态检查
            result = subprocess.run(
                ['openclaw', 'subagents', 'list', '--recent-minutes', '60'],
                capture_output=True, text=True, timeout=10
            )
            # 解析输出...（简化处理）
            return {"status": "unknown", "output": result.stdout}
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def _is_task_stalled(self, task_id: str, timeout: int = 300) -> bool:
        """判断任务是否超时/僵死"""
        task_state = self.state['subtasks'].get(task_id, {})
        spawned_at = task_state.get('spawned_at')
        if not spawned_at:
            return False
        
        spawned_time = datetime.fromisoformat(spawned_at)
        elapsed = (datetime.now(timezone.utc) - spawned_time).total_seconds()
        
        return elapsed > timeout and task_state.get('status') == 'running'
    
    def _get_fallback_task(self, task: Dict) -> Optional[Dict]:
        """获取降级后的备选任务"""
        fallback = task.get('fallback')
        if not fallback:
            return None
        
        # 创建降级任务（简化版）
        fallback_task = task.copy()
        fallback_task['task'] = fallback.get('simplified_prompt', task['task'])
        fallback_task['model'] = fallback.get('model', task.get('model'))
        fallback_task['timeout'] = fallback.get('timeout', 180)  # 更短的超时
        fallback_task['is_fallback'] = True
        
        return fallback_task
    
    def _generate_partial_result(self, task: Dict) -> Dict:
        """当所有重试都失败时，生成部分结果"""
        return {
            "task_id": task['id'],
            "status": "failed_all_retries",
            "summary": f"任务 {task['id']} 在 {self.max_retries} 次重试后仍失败",
            "details": "无法获取该维度的分析数据。报告中此部分将标记为'数据不可用'。",
            "confidence": 0,
            "partial": True,
            "suggestions": task.get('failure_suggestions', [
                "该维度数据获取超时，可能原因：数据源过大、网络延迟、API限制"
            ])
        }
    
    def handle_timeout(self, task: Dict, session_key: str) -> Dict:
        """处理超时任务：重试 → 降级 → 部分结果"""
        task_id = task['id']
        retry_count = self.state['retry_count'].get(task_id, 0)
        
        print(f"⚠️ 任务 {task_id} 超时 (重试 {retry_count}/{self.max_retries})")
        
        # 1. 尝试重试
        if retry_count < self.max_retries:
            self.state['retry_count'][task_id] = retry_count + 1
            self._save_state()
            
            # 返回重试指令
            return {
                "action": "retry",
                "task": task,
                "retry_count": retry_count + 1,
                "reason": f"超时，第 {retry_count + 1} 次重试",
                "session_key": session_key
            }
        
        # 2. 重试用完，尝试降级方案
        fallback = self._get_fallback_task(task)
        if fallback and task_id not in self.state['fallback_used']:
            self.state['fallback_used'].append(task_id)
            self._save_state()
            
            print(f"🔻 任务 {task_id} 切换到降级方案")
            return {
                "action": "fallback",
                "task": fallback,
                "reason": "主方案超时，执行降级方案",
                "original_session_key": session_key
            }
        
        # 3. 所有方案失败，生成部分结果
        print(f"❌ 任务 {task_id} 所有方案均失败，生成部分结果")
        return {
            "action": "partial",
            "result": self._generate_partial_result(task),
            "reason": "超过最大重试次数且无降级方案"
        }
    
    def run(self):
        """主监控循环"""
        tasks = self._load_tasks()
        
        print(f"🔍 Swarm Watchdog 启动")
        print(f"   配置文件: {self.config_path}")
        print(f"   轮询间隔: {self.poll_interval}s")
        print(f"   最大重试: {self.max_retries}")
        print(f"   监控任务: {[t['id'] for t in tasks]}")
        
        while True:
            # 检查所有运行中的任务
            for task in tasks:
                task_id = task['id']
                task_state = self.state['subtasks'].get(task_id, {})
                
                if task_state.get('status') == 'running':
                    session_key = task_state.get('session_key')
                    
                    # 检查是否超时
                    if self._is_task_stalled(task_id, task.get('timeout', 300)):
                        result = self.handle_timeout(task, session_key)
                        
                        if result['action'] == 'retry':
                            print(f"🔄 触发重试: {task_id}")
                            # 实际环境中这里会调用 sessions_spawn
                        elif result['action'] == 'fallback':
                            print(f"🔻 触发降级: {task_id}")
                            # 实际环境中这里会调用 sessions_spawn 执行 fallback
                        elif result['action'] == 'partial':
                            print(f"📄 生成部分结果: {task_id}")
                            # 保存部分结果
                    
            # 检查是否全部完成
            all_done = all(
                self.state['subtasks'].get(t['id'], {}).get('status') in 
                ['completed', 'failed', 'partial']
                for t in tasks
            )
            
            if all_done:
                print("✅ 所有任务已处理完毕")
                self.state['status'] = 'completed'
                self._save_state()
                break
            
            time.sleep(self.poll_interval)
        
        return self.state


def main():
    parser = argparse.ArgumentParser(description='Swarm Watchdog - 子任务健康监控')
    parser.add_argument('--config', required=True, help='任务配置文件路径')
    parser.add_argument('--poll-interval', type=int, default=30, help='轮询间隔(秒)')
    parser.add_argument('--max-retries', type=int, default=2, help='最大重试次数')
    parser.add_argument('--check-once', action='store_true', help='仅检查一次后退出')
    
    args = parser.parse_args()
    
    watchdog = SwarmWatchdog(
        config_path=args.config,
        poll_interval=args.poll_interval,
        max_retries=args.max_retries
    )
    
    if args.check_once:
        # 单次检查模式（用于手动触发）
        state = watchdog._load_state()
        tasks = watchdog._load_tasks()
        
        print("📊 当前 Swarm 状态:")
        for task in tasks:
            task_id = task['id']
            task_state = state['subtasks'].get(task_id, {})
            status = task_state.get('status', 'unknown')
            retry = state['retry_count'].get(task_id, 0)
            print(f"   {task_id}: {status} (重试{retry}/{args.max_retries})")
        
        # 检查是否有超时任务
        stalled = [t for t in tasks if watchdog._is_task_stalled(t['id'])]
        if stalled:
            print(f"\n⚠️ 发现 {len(stalled)} 个超时任务:")
            for task in stalled:
                print(f"   - {task['id']}: 建议重试或降级")
        else:
            print("\n✅ 无超时任务")
    else:
        # 持续监控模式
        final_state = watchdog.run()
        
        # 输出最终报告
        print("\n" + "="*50)
        print("📋 Swarm 执行总结")
        print("="*50)
        
        for task_id, task_state in final_state['subtasks'].items():
            status = task_state.get('status', 'unknown')
            retry = final_state['retry_count'].get(task_id, 0)
            icon = "✅" if status == 'completed' else "⚠️" if status == 'partial' else "❌"
            print(f"{icon} {task_id}: {status} (重试{retry}次)")
        
        if final_state['fallback_used']:
            print(f"\n🔻 使用降级方案的任务: {final_state['fallback_used']}")


if __name__ == '__main__':
    main()
