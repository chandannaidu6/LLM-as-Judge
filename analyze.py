import json
import statistics

METRICS = [
    "readability", "perceived_robustness", "maintenance_confidence",
    "perceived_author_competence", "hidden_complexity", "willingness_to_approve"
]

def main():
    with open("results/llm_judge_raw.json") as f:
        data = json.load(f)
    grouped = {}
    for entry in data:
        sid = entry["solution_id"]
        grouped.setdefault(sid, []).append(entry)

    lines = []
    lines.append("=" * 60)
    lines.append("LLM-J RESULTS SUMMARY")
    lines.append("=" * 60)

    for sol_id, entries in grouped.items():
        lines.append(f"\nSolution: {sol_id.upper()} ({len(entries)} runs)")
        lines.append("-" * 40)
        for metric in METRICS:
            scores = [e[metric] for e in entries]
            avg  = statistics.mean(scores)
            stdev = statistics.stdev(scores) if len(scores) > 1 else 0.0
            lines.append(f"  {metric:<35} avg={avg:.2f}  stdev={stdev:.2f}")

        approvals = sum(1 for e in entries if e["merge_decision"] == "approve")
        lines.append(f"  {'merge_decision (approve rate)':<35} {approvals}/{len(entries)}")

    lines.append("\n" + "=" * 60)
    lines.append("CROSS-SOLUTION COMPARISON (avg per metric)")
    lines.append("=" * 60)
    header = f"{'Metric':<35}" + "".join(f"{k.upper():<10}" for k in grouped)
    lines.append(header)
    for metric in METRICS:
        row = f"{metric:<35}"
        for sol_id, entries in grouped.items():
            avg = statistics.mean([e[metric] for e in entries])
            row += f"{avg:<10.2f}"
        lines.append(row)

    summary = "\n".join(lines)
    print(summary)
    with open("results/metrics_summary.txt", "w") as f:
        f.write(summary)
    print("\nSaved: results/metrics_summary")

if __name__ == "__main__":
    main()