---
name: swarm-orchestrator
description: "Parallel multi-agent task orchestration for OpenClaw. Use when a user request involves complex tasks that can be decomposed into independent or loosely-coupled subtasks executed concurrently by specialized sub-agents. Triggers on: 'run a swarm', 'orchestrate agents', 'parallel analysis', 'multi-agent task', 'decompose and execute', 'spawn multiple agents', 'distribute this task', 'coordinate sub-agents', or any complex request that naturally splits into multiple dimensions (research + analysis + writing + coding)."
---

# Swarm Orchestrator

Decompose complex user tasks into parallel subtasks, spawn specialized sub-agents via `sessions_spawn`, monitor execution via `subagents`, collect results, and synthesize a unified output.

## Core Principle

You (the current AI instance) act as the **Coordinator**. Your job:
1. **Decompose** the user's task into a task graph (subtasks + dependencies)
2. **Spawn** sub-agents in parallel using `sessions_spawn` with appropriate models/tools
3. **Monitor** progress using `subagents list`
4. **Collect** results from each sub-agent
5. **Merge** into a coherent final deliverable

## Workflow

### Step 1: Analyze & Decompose

Determine if the task benefits from parallelization:
- **Yes** if: multiple independent dimensions, large data set, time-sensitive, requires diverse skills
- **No** if: tightly sequential, single-step, cheaper to do directly

When parallelizing, identify subtasks. Use these decomposition patterns:

| Pattern | When to Use | Example |
|---------|-------------|---------|
| **By Dimension** | Task has orthogonal aspects | "Analyze stock" → financial + news + valuation + backtest |
| **By Data Chunk** | Large dataset to process | "Summarize 50 reports" → 5 agents × 10 reports each |
| **By Output Format** | Multiple deliverables needed | "Create campaign" → copy + visuals + landing page + email |
| **By Depth** | Broad scan + deep dive | "Research topic" → 3 agents broad search + 1 agent deep synthesis |
| **By Role** | Diverse expertise required | "Launch product" → market research + tech review + legal check |

Read `references/swarm-patterns.md` for detailed pattern guidance and task templates.

### Step 2: Build Task Graph

For each subtask, define:
- `id`: unique identifier (e.g., "finance", "news", "valuation")
- `role`: agent specialization description
- `task`: precise prompt for the sub-agent
- `deps`: list of prerequisite subtask IDs (empty = can start immediately)
- `model`: optional model override (e.g., "glm51" for Chinese writing, "kimi/k2p6" for analysis)

Use `scripts/task_graph.py` to validate the dependency graph and detect cycles:
```bash
python3 ~/.openclaw/workspace/skills/swarm-orchestrator/scripts/task_graph.py --check
```

### Step 3: Parallel Execution with Resilience

Launch all subtasks whose dependencies are satisfied, with **automatic retry and fallback**:

```python
# Pseudocode — execute via tool calls
for task in ready_tasks:
    sessions_spawn(
        task=task.prompt,
        runtime="subagent", 
        model=task.model,
        mode="run",
        timeoutSeconds=task.timeout or 300,
        label=f"swarm-{task.id}"
    )
```

**Resilience configuration per subtask:**

```json
{
  "id": "backtest",
  "task": "...",
  "timeout": 300,
  "max_retries": 2,
  "retry_delay": 30,
  "fallback": {
    "simplified_prompt": "简化版任务：只获取近1年数据做回测",
    "model": "glm51",
    "timeout": 180
  },
  "failure_suggestions": [
    "数据源过大，建议使用增量数据",
    "可手动指定较小的回测区间"
  ]
}
```

**Retry strategy:**
| Failure Type | Action | Example |
|-------------|--------|---------|
| Timeout (>300s) | Retry with same prompt, +60s timeout | Data fetch timeout |
| Error/exception | Retry with **more explicit** prompt | Ambiguous instructions |
| Stalled (no output) | Kill + respawn with smaller scope | Infinite loop in code |
| All retries exhausted | Execute **fallback** task | Simplified version |
| No fallback defined | Generate **partial result** | Mark as "data unavailable" |

**Concurrency limits:**
- Default max_parallel: **5** sub-agents simultaneously
- Increase to **10** for I/O-bound tasks (web search, file reading)
- Keep at **3** for compute-heavy tasks (code execution, large model inference)

### Step 4: Monitor & Handle Failures with Watchdog

**Option A — Built-in health check (recommended for simple swarms):**

Poll sub-agent status every 30-60 seconds:
```bash
subagents list
```

**Option B — Watchdog agent (recommended for complex swarms):**

Spawn a dedicated watchdog sub-agent to monitor the swarm:

```bash
# Start watchdog in background
python3 ~/.openclaw/workspace/skills/swarm-orchestrator/scripts/watchdog.py \
  --config /tmp/swarm_tasks.json \
  --poll-interval 30 \
  --max-retries 2
```

**Watchdog automatically handles:**
1. **Timeout detection** — Monitors elapsed time, flags stalled tasks
2. **Auto-retry** — Respawns failed tasks up to `max_retries`
3. **Fallback activation** — Switches to simplified task if retries exhausted
4. **Partial result generation** — Creates placeholder output for unrecoverable failures
5. **State persistence** — Saves progress to JSON for recovery after crashes

**Failure handling decision tree:**
```
Task Failed?
  ├─ Can retry? (retry_count < max_retries)
  │   └─ Yes → Respawn with +60s timeout
  │
  ├─ Has fallback?
  │   └─ Yes → Execute simplified fallback task
  │
  └─ No → Generate partial result + mark as "data unavailable"
```

**Manual intervention triggers:**
- Same task fails 3+ times → Likely prompt issue, need human edit
- >50% tasks fail → Abort swarm, report systemic problem to user
- Critical path blocked → Offer partial results or full restart

### Step 5: Collect & Merge (with Partial Results)

Once all sub-agents complete (or exhaust retries), collect outputs. **Handle missing results gracefully:**

**Merge strategy by pattern:**

| Pattern | Merge Approach | Handling Missing Data |
|---------|---------------|----------------------|
| By Dimension | Structured report with sections per dimension | Mark missing section as "数据暂时不可用" |
| By Data Chunk | Concatenate + deduplicate + create index | Skip failed chunks, note coverage % |
| By Output Format | Package as multi-file deliverable | Include placeholder for failed outputs |
| By Depth | Integrate deep findings into broad scan summary | Use broad scan as baseline if deep dive fails |
| By Role | Executive summary + append per-role detailed findings | Note which roles contributed / which didn't |

**Use `scripts/result_merger.py` with partial mode:**

```bash
python3 ~/.openclaw/workspace/skills/swarm-orchestrator/scripts/result_merger.py \
  --inputs /tmp/swarm_results/*.json \
  --mode structured-report \
  --output /tmp/final_report.md \
  --allow-partial  # 允许合并部分结果
```

**Partial result marker format:**
```json
{
  "task_id": "backtest",
  "status": "failed_all_retries",
  "partial": true,
  "summary": "回测数据获取超时",
  "suggestions": ["数据源过大，建议使用增量数据"],
  "impact": "估值分析缺少历史表现维度，评级可能偏低"
}
```

**Final report should:**
1. Clearly mark which sections used partial data
2. Explain why data is missing (timeout / error / skipped)
3. Adjust confidence scores downward for incomplete inputs
4. Suggest follow-up actions to fill gaps

### Step 6: Deliver

Present to user:
- Executive summary (2-3 sentences)
- What each sub-agent contributed
- Any failures or gaps and how they were handled
- Final deliverable (document/link/artifact)

## Task Prompt Templates

Each sub-agent receives a prompt structured as:

```
You are a {role} working on part of a larger project.

YOUR SPECIFIC TASK:
{detailed task description}

CONTEXT FROM OTHER AGENTS:
{relevant upstream results (if any)}

OUTPUT REQUIREMENTS:
- Format: {json/markdown/bullet_list/etc.}
- Length: {guideline}
- Include: {specific elements}
- Return your result as plain text in the final message.
```

## Resilience Configuration per Subtask

Add these fields to each subtask for automatic retry and fallback:

```json
{
  "id": "backtest",
  "task": "Run 5-year backtest on TSLA.US...",
  "timeout": 300,
  "max_retries": 2,
  "retry_delay": 30,
  "fallback": {
    "simplified_prompt": "Run 1-year backtest on TSLA.US with basic metrics only",
    "model": "glm51",
    "timeout": 180
  },
  "failure_suggestions": [
    "Data source too large — consider incremental data",
    "Try shorter backtest interval"
  ]
}
```

**Field reference:**
| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `timeout` | int | 300 | Max execution seconds |
| `max_retries` | int | 0 | Retry attempts after timeout |
| `retry_delay` | int | 30 | Seconds to wait before retry |
| `fallback` | object | null | Simplified task if all retries fail |
| `fallback.simplified_prompt` | string | — | Reduced-scope task description |
| `fallback.model` | string | — | Lightweight model for fallback |
| `fallback.timeout` | int | 180 | Shorter timeout for fallback |
| `failure_suggestions` | string[] | [] | Human-readable recovery tips |

## State Tracking

Track swarm execution state in memory or workspace files:

```json
{
  "swarm_id": "uuid",
  "user_task": "original request",
  "status": "running|completed|partial|failed",
  "subtasks": {
    "task_id": {
      "status": "pending|running|completed|failed",
      "spawned_at": "ISO timestamp",
      "completed_at": "ISO timestamp",
      "result_summary": "...",
      "session_key": "..."
    }
  }
}
```

## Advanced Patterns

### Recursive Swarm
A sub-agent can itself spawn sub-agents for its subtask. Use sparingly — depth > 2 creates coordination overhead.

### Streaming Merge
For long-running tasks, merge partial results incrementally instead of waiting for all to finish. Update user on progress.

### Human-in-the-Loop
For high-stakes tasks, pause after decomposition and ask user to approve/Edit the task graph before execution.

## Constraints

- Do NOT spawn more than **10** sub-agents simultaneously unless explicitly justified
- Each sub-agent timeout default: **300 seconds** (extend to 600 for large data tasks)
- Total swarm timeout: **20 minutes** (notify user if exceeded)
- Max retries per subtask: **2** (3 total attempts including original)
- Always clean up failed/stale sub-agents with `subagents kill`
- Never pass sensitive user data to sub-agents without user consent
- **Graceful degradation**: A swarm with 60% successful subtasks should still deliver usable results
