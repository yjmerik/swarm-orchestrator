# Swarm Decomposition Patterns & Templates

Reference for the Coordinator when deciding how to decompose tasks.

## Pattern 1: By Dimension (多维分析)

**When**: Task has 3-6 orthogonal aspects that each need specialist analysis.
**Examples**:
- Investment analysis → Financial + News + Valuation + Backtest + Moat
- Product review → Tech + Market + UX + Pricing + Legal
- City trip plan → Flights + Hotels + Activities + Food + Transport

**Task Graph Example**:
```json
{
  "subtasks": [
    {"id": "finance", "role": "financial analyst", "deps": []},
    {"id": "news", "role": "news researcher", "deps": []},
    {"id": "backtest", "role": "quant analyst", "deps": []},
    {"id": "valuation", "role": "valuation analyst", "deps": ["finance", "news"]},
    {"id": "report", "role": "report writer", "deps": ["finance", "news", "backtest", "valuation"]}
  ]
}
```

**Merge**: Structured report with per-dimension sections + executive summary.

---

## Pattern 2: By Data Chunk (数据分片)

**When**: Large dataset or document collection to process.
**Examples**:
- Summarize 100 earnings call transcripts → 5 agents × 20 transcripts
- Process 10,000 rows of data → 4 agents × 2,500 rows
- Review 50 legal contracts → 5 agents × 10 contracts

**Task Graph Example**:
```json
{
  "subtasks": [
    {"id": "chunk_a", "role": "document analyst", "task": "Analyze transcripts 1-20", "deps": []},
    {"id": "chunk_b", "role": "document analyst", "task": "Analyze transcripts 21-40", "deps": []},
    {"id": "chunk_c", "role": "document analyst", "task": "Analyze transcripts 41-60", "deps": []},
    {"id": "chunk_d", "role": "document analyst", "task": "Analyze transcripts 61-80", "deps": []},
    {"id": "chunk_e", "role": "document analyst", "task": "Analyze transcripts 81-100", "deps": []},
    {"id": "synthesis", "role": "synthesis writer", "task": "Merge all chunk summaries into unified report", "deps": ["chunk_a", "chunk_b", "chunk_c", "chunk_d", "chunk_e"]}
  ]
}
```

**Merge**: Concatenate chunk outputs → deduplicate → create thematic index.

---

## Pattern 3: By Output Format (多格式交付)

**When**: User needs multiple deliverable formats from same source material.
**Examples**:
- Campaign launch → Ad copy + Landing page + Email sequence + Social posts + Slide deck
- Research paper → Abstract + Full paper + Presentation slides + Dataset + Blog post
- Product spec → PRD + API docs + User manual + Marketing brief

**Task Graph Example**:
```json
{
  "subtasks": [
    {"id": "source", "role": "researcher", "task": "Gather and organize all source material", "deps": []},
    {"id": "copy", "role": "copywriter", "task": "Write ad copy based on source", "deps": ["source"]},
    {"id": "landing", "role": "frontend writer", "task": "Write landing page HTML/copy", "deps": ["source"]},
    {"id": "email", "role": "email specialist", "task": "Write email sequence", "deps": ["source"]},
    {"id": "social", "role": "social media writer", "task": "Write social posts", "deps": ["source"]},
    {"id": "slides", "role": "presentation designer", "task": "Create slide deck outline", "deps": ["source", "copy"]}
  ]
}
```

**Merge**: Package as multi-file deliverable or structured document with sections.

---

## Pattern 4: By Depth (广度扫描 + 深度钻取)

**When**: Need broad coverage first, then deep dive on promising findings.
**Examples**:
- Market opportunity scan → 5 agents scan 5 sectors → 1 agent deep-dives top 2
- Bug triage → 3 agents classify 100 bugs → 1 agent investigates critical ones
- Content research → 4 agents gather sources → 1 agent writes deep synthesis

**Task Graph Example**:
```json
{
  "subtasks": [
    {"id": "scan_a", "role": "researcher", "task": "Scan sector A for opportunities", "deps": []},
    {"id": "scan_b", "role": "researcher", "task": "Scan sector B for opportunities", "deps": []},
    {"id": "scan_c", "role": "researcher", "task": "Scan sector C for opportunities", "deps": []},
    {"id": "rank", "role": "analyst", "task": "Rank all findings, identify top 2 sectors", "deps": ["scan_a", "scan_b", "scan_c"]},
    {"id": "deep_a", "role": "subject expert", "task": "Deep analysis of top sector", "deps": ["rank"]},
    {"id": "deep_b", "role": "subject expert", "task": "Deep analysis of runner-up sector", "deps": ["rank"]}
  ]
}
```

**Merge**: Broad scan summary + deep dive findings as appendices.

---

## Pattern 5: By Role (多专家会诊)

**When**: Decision requires diverse expertise with potential conflicts.
**Examples**:
- Architecture decision → Backend + Frontend + DevOps + Security + Product
- Legal strategy → Corporate lawyer + IP specialist + Litigator + Compliance
- Medical diagnosis → Radiologist + Pathologist + Oncologist + Geneticist

**Task Graph Example**:
```json
{
  "subtasks": [
    {"id": "backend", "role": "backend architect", "task": "Evaluate backend implications", "deps": []},
    {"id": "frontend", "role": "frontend architect", "task": "Evaluate frontend implications", "deps": []},
    {"id": "devops", "role": "DevOps engineer", "task": "Evaluate infrastructure implications", "deps": []},
    {"id": "security", "role": "security engineer", "task": "Evaluate security implications", "deps": []},
    {"id": "product", "role": "product manager", "task": "Evaluate product implications", "deps": []},
    {"id": "arbitration", "role": "technical lead", "task": "Resolve conflicts, make recommendation", "deps": ["backend", "frontend", "devops", "security", "product"]}
  ]
}
```

**Merge**: Per-role findings + conflict resolution + unified recommendation.

---

## Quick Decision Matrix

| User Request Signals | Recommended Pattern |
|---------------------|---------------------|
| "Analyze X from multiple angles" | By Dimension |
| "Process these 50 files" | By Data Chunk |
| "Create a campaign with X, Y, Z" | By Output Format |
| "Research this broadly then go deep" | By Depth |
| "Get experts to review this" | By Role |
