#!/usr/bin/env python3
"""
Swarm Result Merger
Merge outputs from multiple sub-agents into unified deliverables.

Usage:
    python result_merger.py --inputs /tmp/swarm_results/*.json --mode structured-report --output /tmp/final.md
    python result_merger.py --inputs /tmp/swarm_results/*.txt --mode concatenate --output /tmp/combined.txt
    python result_merger.py --inputs /tmp/swarm_results/*.json --mode executive-summary --output /tmp/summary.md

Input formats supported:
- .json files with {"summary": "...", "details": "...", "confidence": 0.9}
- .txt / .md files (raw text)
- .json files with any structure (uses first text field found)

Modes:
- structured-report: Sections per subtask + executive summary
- concatenate: Join all outputs with separators
- executive-summary: Brief overview + confidence scores
- dimension-matrix: Table comparing subtask results
"""

import argparse
import json
import re
import sys
from pathlib import Path
from datetime import datetime


def load_result(path):
    """Load a single result file, returning dict with content and metadata."""
    p = Path(path)
    if not p.exists():
        return {"id": p.stem, "error": f"File not found: {path}", "content": "", "is_partial": False}
    
    text = p.read_text(encoding="utf-8", errors="ignore")
    
    if p.suffix == ".json":
        try:
            data = json.loads(text)
            # Extract text content from common fields
            content = data.get("summary", "") or data.get("content", "") or data.get("result", "") or data.get("output", "")
            if not content and isinstance(data, dict):
                # Find first string field
                for k, v in data.items():
                    if isinstance(v, str) and len(v) > 20:
                        content = v
                        break
            return {
                "id": p.stem,
                "content": content,
                "confidence": data.get("confidence", 0.5) if not data.get("partial") else 0.1,
                "is_partial": data.get("partial", False),
                "raw": data
            }
        except json.JSONDecodeError:
            return {"id": p.stem, "content": text, "confidence": 0.5, "is_partial": False, "raw": {}}
    else:
        return {"id": p.stem, "content": text, "confidence": 0.5, "is_partial": False, "raw": {}}


def generate_executive_summary(results, user_task="", allow_partial=True):
    """Generate 2-3 sentence executive summary."""
    n = len(results)
    # For partial results, use lower confidence
    confidences = [r["confidence"] for r in results]
    avg_conf = sum(confidences) / n if n > 0 else 0
    
    partial_count = sum(1 for r in results if r.get("is_partial"))
    complete_count = n - partial_count
    
    # Extract key facts from summaries
    all_text = " ".join(r["content"][:200] for r in results if r["content"])
    
    lines = [
        f"## Executive Summary",
        f"",
        f"**Task:** {user_task or 'Swarm execution'}",
        f"**Sub-agents:** {n} (✅ {complete_count} complete, ⚠️ {partial_count} partial)",
        f"**Avg confidence:** {avg_conf:.0%}",
    ]
    
    if allow_partial and partial_count > 0:
        lines.append(f"**Data completeness:** {(complete_count/n)*100:.0f}% (some dimensions used fallback data)")
    
    lines.extend([
        f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"",
    ])
    
    # Summarize what each agent did
    lines.append("### What each agent contributed:")
    for r in results:
        if r.get("is_partial"):
            status = "⚠️"
            label = "PARTIAL"
        elif r["confidence"] > 0.5:
            status = "✅"
            label = "OK"
        else:
            status = "🔴"
            label = "LOW"
        
        preview = r["content"][:120].replace("\n", " ") if r["content"] else "(no output)"
        if r.get("is_partial"):
            lines.append(f"- {status} **{r['id']}** ({label}): {preview}...")
        else:
            lines.append(f"- {status} **{r['id']}** ({r['confidence']:.0%} confidence): {preview}...")
    
    lines.append("")
    
    # Key takeaways
    lines.append("### Key Takeaways:")
    # Simple heuristic: look for sentences with numbers or strong claims
    sentences = re.split(r'[.!?]\s+', all_text)
    strong_sentences = [s for s in sentences if len(s) > 30 and (re.search(r'\d', s) or any(w in s.lower() for w in ["key", "main", "primary", "important", "significant", "major"]))]
    for s in strong_sentences[:5]:
        lines.append(f"- {s.strip()}.")
    
    if partial_count > 0:
        lines.append("")
        lines.append("⚠️ **Note:** Some dimensions used partial or fallback data. Confidence for those sections is reduced.")
    
    return "\n".join(lines)


def generate_structured_report(results, user_task="", allow_partial=True):
    """Generate full structured report with per-section subtask outputs."""
    
    partial_count = sum(1 for r in results if r.get("is_partial"))
    
    lines = [
        f"# Swarm Execution Report",
        f"",
        f"**Original Task:** {user_task or 'General swarm execution'}",
        f"**Execution Time:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**Sub-agents:** {len(results)} ({len(results) - partial_count} complete, {partial_count} partial)",
        f"",
        f"---",
        f"",
    ]
    
    if allow_partial and partial_count > 0:
        lines.append("> ⚠️ **Data Completeness Warning:** This report includes partial results from sub-agents that timed out or failed. "
                     "Sections marked with ⚠️ used fallback data or simplified analysis. Confidence scores for those sections are reduced.\n")
    
    # Executive summary
    lines.append(generate_executive_summary(results, user_task, allow_partial))
    lines.append("")
    lines.append("---")
    lines.append("")
    
    # Detailed sections per subtask
    lines.append("## Detailed Findings")
    lines.append("")
    
    for r in results:
        if r.get("is_partial"):
            confidence_emoji = "⚠️"
            confidence_label = "PARTIAL DATA"
        else:
            confidence_emoji = "🟢" if r["confidence"] > 0.8 else "🟡" if r["confidence"] > 0.5 else "🔴"
            confidence_label = f"{r['confidence']:.0%} confidence"
        
        lines.append(f"### {r['id']} {confidence_emoji} ({confidence_label})")
        lines.append("")
        
        if r.get("is_partial"):
            lines.append("⚠️ **This section uses partial or fallback data.**")
            lines.append("")
            raw = r.get("raw", {})
            if raw.get("suggestions"):
                lines.append("**Why data is incomplete:**")
                for s in raw["suggestions"]:
                    lines.append(f"- {s}")
                lines.append("")
            if raw.get("impact"):
                lines.append(f"**Impact on overall analysis:** {raw['impact']}")
                lines.append("")
        
        if r.get("error"):
            lines.append(f"❌ **Error:** {r['error']}")
        else:
            lines.append(r["content"] if r["content"] else "*(No output generated)*")
        lines.append("")
        lines.append("---")
        lines.append("")
    
    return "\n".join(lines)


def generate_concatenate(results):
    """Simply concatenate all outputs with separators."""
    parts = []
    for r in results:
        parts.append(f"## {r['id']}\n")
        if r.get("error"):
            parts.append(f"ERROR: {r['error']}\n")
        else:
            parts.append(r["content"] if r["content"] else "(empty)\n")
        parts.append("\n---\n\n")
    return "\n".join(parts)


def generate_dimension_matrix(results):
    """Generate comparison matrix table."""
    lines = [
        "## Dimension Comparison Matrix",
        "",
        "| Sub-agent | Confidence | Key Finding | Status |",
        "|-----------|------------|-------------|--------|",
    ]
    
    for r in results:
        status = "✅ Complete" if r["confidence"] > 0.5 and not r.get("error") else "❌ Failed" if r.get("error") else "⚠️ Low confidence"
        finding = r["content"][:60].replace("\n", " ") if r["content"] else "N/A"
        lines.append(f"| {r['id']} | {r['confidence']:.0%} | {finding}... | {status} |")
    
    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Swarm Result Merger")
    parser.add_argument("--inputs", "-i", nargs="+", required=True, help="Input result files (supports glob)")
    parser.add_argument("--mode", "-m", choices=["structured-report", "concatenate", "executive-summary", "dimension-matrix"],
                       default="structured-report", help="Merge mode")
    parser.add_argument("--output", "-o", required=True, help="Output file path")
    parser.add_argument("--task", "-t", default="", help="Original user task description")
    parser.add_argument("--allow-partial", action="store_true", 
                       help="Allow merging of partial results (mark incomplete sections)")
    args = parser.parse_args()
    
    # Expand globs and collect files
    import glob
    all_files = []
    for pattern in args.inputs:
        if "*" in pattern or "?" in pattern:
            all_files.extend(glob.glob(pattern))
        else:
            all_files.append(pattern)
    
    # Remove duplicates while preserving order
    seen = set()
    unique_files = []
    for f in all_files:
        if f not in seen:
            seen.add(f)
            unique_files.append(f)
    
    if not unique_files:
        print("Error: No input files found", file=sys.stderr)
        sys.exit(1)
    
    # Load all results
    results = [load_result(f) for f in unique_files]
    
    # Generate merged output
    if args.mode == "structured-report":
        output = generate_structured_report(results, args.task, args.allow_partial)
    elif args.mode == "concatenate":
        output = generate_concatenate(results)
    elif args.mode == "executive-summary":
        output = generate_executive_summary(results, args.task, args.allow_partial)
    elif args.mode == "dimension-matrix":
        output = generate_dimension_matrix(results)
    else:
        output = generate_structured_report(results, args.task, args.allow_partial)
    
    # Write output
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(output, encoding="utf-8")
    
    print(f"✅ Merged {len(results)} results into {args.output}")
    print(f"   Mode: {args.mode}")
    print(f"   Total output length: {len(output)} chars")
    
    complete = sum(1 for r in results if not r.get("is_partial"))
    partial = sum(1 for r in results if r.get("is_partial"))
    avg_conf = sum(r['confidence'] for r in results) / len(results)
    
    print(f"   Complete results: {complete}, Partial: {partial}")
    print(f"   Avg confidence: {avg_conf:.0%}")


if __name__ == "__main__":
    main()
