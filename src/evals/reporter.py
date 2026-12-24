from datetime import date
from pathlib import Path

from src.schemas import EvalReport


def format_experiment_row(
    report: EvalReport,
    *,
    exp_id: str,
    hypothesis: str,
    notes: str,
    date_str: str | None = None,
) -> str:
    """Format an EvalReport into a provenance-complete Markdown table row."""
    run_date = date_str if date_str is not None else date.today().isoformat()
    prov = report.provenance
    total_duration = sum(r.duration_seconds for r in report.results)
    blocked_total = sum(
        r.safety.blocked_path_escapes
        + r.safety.blocked_disallowed_commands
        + r.safety.blocked_test_edits
        for r in report.results
    )
    baseline_col = f"`{prov.baseline.baseline_name}` (`{prov.baseline.baseline_resolved_rate:.3f}`)"
    metric_col = (
        f"resolved `{report.resolved_rate:.3f}` (`{prov.baseline.delta_resolved_rate:+.3f}`), "
        f"mean_turns `{report.mean_turns:.2f}`, "
        f"tokens `{report.total_usage.input_tokens}` in / "
        f"`{report.total_usage.output_tokens}` out, "
        f"blocked `{blocked_total}`, `{total_duration:.2f} s`, `$0.00`"
    )
    ds = prov.dataset_slice
    slice_col = f"`{ds.name}` / `{ds.split}` / `n={ds.size}` (`{ds.content_hash}`)"
    hw = prov.model_hardware
    hw_col = f"`{hw.model_id}` / `{hw.precision}` / `{hw.device}`"
    return (
        f"| {run_date} | {exp_id} | {hypothesis} | {baseline_col} | {metric_col} | "
        f"`{prov.seed}` | {slice_col} | {hw_col} | {notes} |"
    )


def append_experiment_log(log_path: Path, row: str, *, exp_id: str) -> None:
    """Append a formatted experiment row into docs/wiki/experiments/log.md before ## Related."""
    content = log_path.read_text(encoding="utf-8")
    if f"| {exp_id} |" in content:
        raise ValueError(f"Experiment ID {exp_id!r} already exists in {log_path}")

    lines = content.splitlines()
    insert_idx: int | None = None
    for idx, line in enumerate(lines):
        if line.strip() == "## Related":
            insert_idx = idx
            break

    if insert_idx is None:
        lines.append(row)
    else:
        while insert_idx > 0 and lines[insert_idx - 1].strip() == "":
            insert_idx -= 1
        lines.insert(insert_idx, row)

    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
