# Swarm Resilience Patterns

## 1. 超时重试模式 (Timeout Retry)

### 场景
子任务因网络延迟、数据量大、API限频而超时。

### 实现
```json
{
  "id": "backtest",
  "timeout": 300,
  "max_retries": 2,
  "retry_delay": 30
}
```

### 行为
1. 第1次超时 → 等待30s → 重试（timeout + 60s）
2. 第2次超时 → 等待30s → 重试（timeout + 120s）
3. 第3次超时 → 触发降级方案

### 最佳实践
- `max_retries` ≤ 2（超过3次意味着任务本身有问题）
- 每次重试增加60s timeout buffer
- 重试前检查是否为临时问题（网络 vs 逻辑错误）

---

## 2. 降级方案模式 (Fallback)

### 场景
主方案多次失败后，切换到简化版本继续交付。

### 实现
```json
{
  "id": "backtest",
  "task": "5年历史回测...",
  "fallback": {
    "simplified_prompt": "1年历史回测...",
    "model": "glm51",
    "timeout": 180
  }
}
```

### 降级策略矩阵

| 主方案失败原因 | 降级策略 | 示例 |
|--------------|---------|------|
| 数据量过大 | 缩短时间范围 | 5年 → 1年 |
| 复杂分析超时 | 简化分析维度 | 10个指标 → 3个核心指标 |
| 多步骤脚本失败 | 跳过可选步骤 | 含可视化 → 纯文字报告 |
| 高算力模型超时 | 切换轻量模型 | k2p6 → glm51 |
| 外部API限频 | 减少API调用 | 全量搜索 → 精简搜索 |

### 关键原则
- 降级方案必须在**更短的时间**内完成
- 降级方案应保留**核心价值**（而非完全放弃）
- 降级方案应使用**更便宜的模型/资源**

---

## 3. 部分结果模式 (Partial Result)

### 场景
所有重试和降级方案都失败，但仍需输出报告。

### 实现
```json
{
  "task_id": "backtest",
  "status": "failed_all_retries",
  "partial": true,
  "summary": "回测数据获取超时",
  "confidence": 0.1,
  "suggestions": ["数据源过大..."],
  "impact": "估值分析缺少历史表现维度"
}
```

### 报告标记
- ⚠️ 明确标记哪些章节使用了部分数据
- 解释为什么数据不完整
- 说明对整体分析的影响
- 提供后续补救建议

---

## 4. 健康检查模式 (Health Check)

### 场景
长时间运行的Swarm需要监控子任务健康状态。

### 实现

**轻量级（简单Swarm）：**
```bash
# 手动轮询
subagents list
```

**重量级（复杂Swarm）：**
```bash
# 启动守护进程
python3 watchdog.py \
  --config tasks.json \
  --poll-interval 30 \
  --max-retries 2
```

### Watchdog功能
1. **超时检测**：监控elapsed time，标记stalled任务
2. **自动重试**：respawn失败任务（up to max_retries）
3. **降级激活**：切换到fallback任务
4. **部分结果生成**：为不可恢复失败创建占位输出
5. **状态持久化**：保存进度到JSON，崩溃后可恢复

---

## 5. 数据分片模式 (Data Chunking)

### 场景
单个任务的数据量超过处理能力。

### 实现
```json
{
  "id": "backtest_5y",
  "task": "回测TSLA 5年数据",
  "deps": [],
  "split_strategy": {
    "enabled": true,
    "chunk_size": "1y",
    "max_chunks": 5,
    "merge_function": "concatenate"
  }
}
```

### 效果
- 1个大任务 → 5个小任务（各处理1年数据）
- 并行执行，总时间≈1个chunk的时间
- 失败时只影响1个chunk，可单独重试

---

## 6. 断路器模式 (Circuit Breaker)

### 场景
同一类型的任务连续失败，可能是系统性问题。

### 实现
```python
# 伪代码
if consecutive_failures_same_type >= 3:
    circuit_breaker.open()
    # 暂停该类任务，通知人工介入
    alert_user("Multiple failures in data-fetch tasks — possible API issue")
```

### 行为
- 连续3次同类失败 → 暂停该类任务
- 通知用户系统性问题
- 提供手动重试选项

---

## 7. 缓存复用模式 (Result Caching)

### 场景
相同或相似的任务被多次执行，浪费资源。

### 实现
```json
{
  "id": "finance",
  "cache_key": "TSLA_financial_2021_2025",
  "cache_ttl": 3600,
  "task": "分析TSLA财务数据..."
}
```

### 行为
1. 执行前检查cache
2. 命中cache → 直接返回缓存结果
3. 未命中cache → 执行任务，保存结果到cache
4. 超时不重试有cache的任务

---

## 配置示例：完整的Resilience配置

```json
{
  "subtasks": [
    {
      "id": "backtest",
      "task": "5年历史回测...",
      "timeout": 300,
      "max_retries": 2,
      "retry_delay": 30,
      "fallback": {
        "simplified_prompt": "1年回测...",
        "model": "glm51",
        "timeout": 180
      },
      "failure_suggestions": [
        "数据源过大，建议使用增量数据",
        "可尝试更短的回测区间"
      ],
      "cache_key": "TSLA_backtest_5y",
      "cache_ttl": 7200,
      "split_strategy": {
        "enabled": true,
        "chunk_size": "1y"
      }
    }
  ]
}
```

## 决策流程图

```
Task Launched
    │
    ├─ Success ──→ Collect Result ──→ Merge
    │
    └─ Timeout/Error
        │
        ├─ Retry Count < Max?
        │   ├─ Yes ──→ Wait 30s ──→ Respawn (timeout + 60s)
        │   └─ No ──→ Check Fallback
        │       ├─ Fallback Exists?
        │       │   ├─ Yes ──→ Execute Fallback Task
        │       │   └─ No ──→ Generate Partial Result
        │       └─ Fallback Also Fails?
        │           └─ Yes ──→ Generate Partial Result
        │
        └─ All Options Exhausted
            └─→ Mark as "Data Unavailable" in Final Report
```

## 最佳实践总结

1. **Always define fallback**：每个数据/网络密集型任务都应有降级方案
2. **Limit retries**：max_retries ≤ 2，避免无限循环
3. **Shorten fallback timeout**：fallback.timeout < main.timeout
4. **Cheaper fallback model**：fallback使用轻量模型降低成本
5. **Mark partial data clearly**：报告中明确标注不完整数据
6. **Explain impact**：说明缺失数据对整体结论的影响
7. **Cache aggressively**：缓存重复性任务的结果
8. **Split large tasks**：大数据量任务自动分片
9. **Monitor with watchdog**：复杂Swarm使用守护进程
10. **Graceful degradation**：60%成功率的Swarm仍能交付可用结果
