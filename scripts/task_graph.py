#!/usr/bin/env python3
"""
Swarm Task Graph Validator
- Validates dependency graph (detects cycles)
- Performs topological sort to determine execution order
- Outputs JSON with ready batches for parallel execution

Usage:
    python task_graph.py --input tasks.json --check
    python task_graph.py --input tasks.json --order
    python task_graph.py --input tasks.json --batches

Input JSON format:
{
  "subtasks": [
    {"id": "finance", "deps": []},
    {"id": "news", "deps": []},
    {"id": "valuation", "deps": ["finance", "news"]}
  ]
}
"""

import argparse
import json
import sys
from collections import defaultdict, deque
from pathlib import Path


def detect_cycles(subtasks):
    """Detect cycles in dependency graph using DFS. Returns cycle path or None."""
    graph = defaultdict(list)
    nodes = set()
    for t in subtasks:
        nodes.add(t["id"])
        for dep in t.get("deps", []):
            graph[t["id"]].append(dep)
            nodes.add(dep)
    
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {n: WHITE for n in nodes}
    parent = {}
    
    def dfs(node, path):
        color[node] = GRAY
        path.append(node)
        for neighbor in graph.get(node, []):
            if color[neighbor] == GRAY:
                # Found cycle
                cycle_start = path.index(neighbor)
                return path[cycle_start:] + [neighbor]
            if color[neighbor] == WHITE:
                result = dfs(neighbor, path)
                if result:
                    return result
        path.pop()
        color[node] = BLACK
        return None
    
    for node in nodes:
        if color[node] == WHITE:
            cycle = dfs(node, [])
            if cycle:
                return cycle
    return None


def topological_sort(subtasks):
    """Return topologically sorted list of task IDs."""
    in_degree = defaultdict(int)
    graph = defaultdict(list)
    nodes = set()
    
    for t in subtasks:
        tid = t["id"]
        nodes.add(tid)
        in_degree[tid]  # ensure exists
        for dep in t.get("deps", []):
            graph[dep].append(tid)
            in_degree[tid] += 1
            nodes.add(dep)
    
    queue = deque([n for n in nodes if in_degree[n] == 0])
    result = []
    
    while queue:
        node = queue.popleft()
        result.append(node)
        for neighbor in graph.get(node, []):
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)
    
    if len(result) != len(nodes):
        raise ValueError("Cycle detected — cannot topological sort")
    return result


def get_execution_batches(subtasks):
    """Group tasks into parallel execution batches based on dependencies."""
    in_degree = defaultdict(int)
    dependents = defaultdict(list)
    task_map = {t["id"]: t for t in subtasks}
    nodes = set(task_map.keys())
    
    for t in subtasks:
        tid = t["id"]
        for dep in t.get("deps", []):
            dependents[dep].append(tid)
            in_degree[tid] += 1
            nodes.add(dep)
    
    # Only include tasks that are actually in our list
    task_ids = set(task_map.keys())
    batches = []
    completed = set()
    remaining = set(task_ids)
    
    while remaining:
        ready = [tid for tid in remaining if in_degree[tid] == 0]
        if not ready:
            raise ValueError("Deadlock detected — cycle in dependencies")
        batches.append(ready)
        for tid in ready:
            completed.add(tid)
            remaining.remove(tid)
            for dep_id in dependents.get(tid, []):
                if dep_id in task_ids:
                    in_degree[dep_id] -= 1
    
    return batches


def validate_task_graph(subtasks):
    """Full validation: check unique IDs, valid deps, no cycles."""
    errors = []
    ids = [t["id"] for t in subtasks]
    
    # Check unique IDs
    if len(ids) != len(set(ids)):
        duplicates = [i for i in ids if ids.count(i) > 1]
        errors.append(f"Duplicate task IDs: {set(duplicates)}")
    
    # Check all deps exist
    for t in subtasks:
        for dep in t.get("deps", []):
            if dep not in ids:
                errors.append(f"Task '{t['id']}' depends on unknown task '{dep}'")
    
    # Check for self-deps
    for t in subtasks:
        if t["id"] in t.get("deps", []):
            errors.append(f"Task '{t['id']}' depends on itself")
    
    # Check cycles
    cycle = detect_cycles(subtasks)
    if cycle:
        errors.append(f"Cycle detected: {' -> '.join(cycle)}")
    
def validate_resilience_config(subtasks):
    """Validate retry/fallback/timeout configuration for each subtask."""
    warnings = []
    
    for t in subtasks:
        tid = t["id"]
        timeout = t.get("timeout", 300)
        retries = t.get("max_retries", 0)
        fallback = t.get("fallback")
        
        # Check for potentially problematic configurations
        if timeout > 600:
            warnings.append(f"Task '{tid}': timeout {timeout}s is very long — consider splitting into smaller subtasks")
        
        if retries > 3:
            warnings.append(f"Task '{tid}': max_retries={retries} is high — each retry costs tokens and time")
        
        if fallback:
            fb_timeout = fallback.get("timeout", 180)
            if fb_timeout >= timeout:
                warnings.append(f"Task '{tid}': fallback timeout ({fb_timeout}s) >= main timeout ({timeout}s) — fallback may also timeout")
            
            if not fallback.get("simplified_prompt"):
                warnings.append(f"Task '{tid}': fallback has no simplified_prompt — retry will use same task")
        else:
            # No fallback defined — warn if task is complex
            task_desc = t.get("task", "")
            if len(task_desc) > 500 or "fetch" in task_desc.lower() or "download" in task_desc.lower():
                warnings.append(f"Task '{tid}': no fallback defined for data-heavy task — consider adding simplified fallback")
        
        # Check for data-heavy keywords that might cause timeout
        task_desc = t.get("task", "")
        data_heavy_keywords = ["5 year", "5年", "10 year", "10年", "historical", "history", "all data", "full dataset", "complete history"]
        if any(kw in task_desc.lower() for kw in data_heavy_keywords) and timeout <= 300:
            warnings.append(f"Task '{tid}': task mentions large dataset but timeout is only {timeout}s — recommend 600s or add fallback")
    
    return warnings


def main():
    parser = argparse.ArgumentParser(description="Swarm Task Graph Validator")
    parser.add_argument("--input", "-i", required=True, help="Path to tasks JSON file")
    parser.add_argument("--check", action="store_true", help="Validate graph and report errors")
    parser.add_argument("--order", action="store_true", help="Output topological order")
    parser.add_argument("--batches", action="store_true", help="Output parallel execution batches")
    args = parser.parse_args()
    
    with open(args.input) as f:
        data = json.load(f)
    
    subtasks = data.get("subtasks", [])
    
    if not subtasks:
        print("Error: No subtasks found", file=sys.stderr)
        sys.exit(1)
    
    errors = validate_task_graph(subtasks)
    warnings = validate_resilience_config(subtasks)
    
    if args.check:
        if errors:
            print("❌ VALIDATION FAILED")
            for e in errors:
                print(f"  - {e}")
            sys.exit(1)
        else:
            print("✅ Task graph is valid")
            print(f"   Tasks: {len(subtasks)}")
            try:
                batches = get_execution_batches(subtasks)
                print(f"   Parallel batches: {len(batches)}")
                print(f"   Max concurrency: {max(len(b) for b in batches)}")
            except ValueError as e:
                print(f"   Batch error: {e}")
            
            if warnings:
                print(f"\n⚠️  Resilience warnings ({len(warnings)}):")
                for w in warnings:
                    print(f"   - {w}")
            else:
                print("\n✅ Resilience config looks good")
            
            sys.exit(0)
    
    if errors:
        print("❌ Cannot proceed — validation errors:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        sys.exit(1)
    
    if args.order:
        order = topological_sort(subtasks)
        print(json.dumps({"execution_order": order}, indent=2))
    
    if args.batches:
        batches = get_execution_batches(subtasks)
        # Enrich with task details
        task_map = {t["id"]: t for t in subtasks}
        enriched = []
        for batch in batches:
            enriched.append([task_map[tid] for tid in batch])
        print(json.dumps({"batches": enriched}, indent=2, ensure_ascii=False))
    
    if not any([args.check, args.order, args.batches]):
        # Default: validate + show batches
        batches = get_execution_batches(subtasks)
        task_map = {t["id"]: t for t in subtasks}
        print(f"✅ Valid: {len(subtasks)} tasks, {len(batches)} batches")
        for i, batch in enumerate(batches, 1):
            names = ", ".join(task_map[tid]["id"] for tid in batch)
            print(f"  Batch {i}: [{names}]")


if __name__ == "__main__":
    main()
