# Swarm Orchestrator

OpenClaw Swarm Orchestrator skill - Parallel multi-agent task orchestration with resilience patterns.

## Overview

Decompose complex user tasks into parallel subtasks, spawn specialized sub-agents, monitor execution, collect results, and synthesize a unified output.

## Features

- **Parallel Execution**: Run multiple AI agents simultaneously for faster analysis
- **Dependency Management**: Automatic task graph validation and topological sorting
- **Resilience Patterns**:
  - Automatic retry with configurable max retries
  - Fallback tasks when primary tasks fail
  - Partial result support for graceful degradation
  - Watchdog monitoring for complex swarms
- **Result Merging**: Structured report generation from multiple agent outputs

## Installation

```bash
# Clone into your OpenClaw skills directory
cd ~/.openclaw/workspace/skills
git clone https://github.com/yjmerik/swarm-orchestrator.git
```

## Usage

### 1. Define Task Graph

Create a JSON file with subtasks and dependencies:

```json
{
  "user_task": "Analyze Tesla (TSLA.US) investment value",
  "subtasks": [
    {
      "id": "finance",
      "role": "financial_analyst",
      "task": "Analyze Tesla's 5-year financial data...",
      "deps": [],
      "timeout": 300,
      "max_retries": 2,
      "fallback": {
        "simplified_prompt": "Analyze Tesla's 2-year financial data...",
        "model": "glm51",
        "timeout": 180
      }
    },
    {
      "id": "news",
      "role": "news_researcher",
      "task": "Search latest Tesla news...",
      "deps": []
    },
    {
      "id": "valuation",
      "role": "valuation_analyst",
      "task": "Calculate PE, PB, PS, SOTP valuation...",
      "deps": ["finance", "news"]
    }
  ]
}
```

### 2. Validate Task Graph

```bash
python3 scripts/task_graph.py --input tasks.json --check
```

### 3. Execute Swarm

Spawn sub-agents in parallel (using OpenClaw sessions_spawn)

### 4. Merge Results

```bash
python3 scripts/result_merger.py \
  --inputs results/*.json \
  --mode structured-report \
  --output final_report.md \
  --allow-partial
```

## Scripts

| Script | Purpose |
|--------|---------|
| `scripts/task_graph.py` | Validate dependency graph, detect cycles, generate execution batches |
| `scripts/result_merger.py` | Merge sub-agent results into structured report |
| `scripts/watchdog.py` | Monitor swarm health, auto-retry failed tasks, activate fallbacks |

## Resilience Patterns

See `references/resilience-patterns.md` for detailed patterns:

1. **Timeout Retry** - Automatic retry with increasing timeouts
2. **Fallback** - Simplified tasks when primary tasks fail
3. **Partial Results** - Graceful degradation with incomplete data
4. **Health Check** - Watchdog monitoring for complex swarms
5. **Data Chunking** - Split large datasets into parallel chunks
6. **Circuit Breaker** - Pause on repeated failures
7. **Result Caching** - Avoid re-executing identical tasks

## Example: Tesla Analysis

This skill was validated with a real-world Tesla (TSLA.US) investment analysis:
- 6 parallel sub-agents (finance, news, backtest, valuation, moat, report)
- 100% success rate with resilience patterns
- 5-year backtest: +131.58% lump sum / +75.28% DCA
- Final rating: HOLD (62/100)

## License

MIT
