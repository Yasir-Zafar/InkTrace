"""Benchmark embedding and tracing speed and the size overhead of frames.

Run from the repository root:

    python -m eval.bench            # full run: 1 KB to 1 MB, median of 20 runs
    python -m eval.bench --runs 3   # quicker, noisier

Writes ``bench.csv``, ``bench_overhead.csv``, ``bench.svg`` and ``bench.md`` to
``eval/results/``. Timings depend on the machine, so the summary records it.
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import platform
import statistics
import time
import warnings
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from inktrace.embed import embed
from inktrace.payload import parse_frames
from inktrace.trace import Outcome, trace

SIZES = {"1 KB": 1_000, "10 KB": 10_000, "100 KB": 100_000, "1 MB": 1_000_000}
INTERVALS = (10, 20, 40, 80)
DEFAULT_INTERVAL = 40
RUNS = 20
# Timings do not depend on the key value, so a fixed key keeps runs comparable.
KEY = bytes(range(32))
DOC_ID, RECIPIENT_ID = 1, 1
MEMO = Path(__file__).resolve().parents[1] / "examples" / "memo.txt"

# Chart tokens: categorical slots 1-2 of the dataviz reference palette, text inks,
# and a recessive grid. Identity never relies on color alone (shapes + labels).
EMBED_COLOR, TRACE_COLOR = "#257de0", "#f47230"
TEXT, MUTED, GRID, SURFACE = "#1f1f1f", "#5c5c5c", "#e4e4e4", "#ffffff"


def sample_text(n_chars: int, source: str) -> str:
    """Repeat ``source`` and cut it at the last word gap before ``n_chars``."""
    text = (source.strip() + "\n\n") * (n_chars // len(source) + 2)
    return text[: text.rfind(" ", 0, n_chars)]


def median_ms(operation: Callable[[], object], runs: int) -> float:
    samples = []
    for _ in range(runs):
        start = time.perf_counter()
        operation()
        samples.append((time.perf_counter() - start) * 1000)
    return statistics.median(samples)


def _embed(text: str, repeat_every: int = DEFAULT_INTERVAL) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # tiny texts in tests
        return embed(text, DOC_ID, RECIPIENT_ID, KEY, repeat_every)


def _lookup(doc_id: int, recipient_id: int) -> str | None:
    return "Bench" if (doc_id, recipient_id) == (DOC_ID, RECIPIENT_ID) else None


def time_sizes(source: str, sizes: dict[str, int], runs: int) -> list[dict[str, object]]:
    """Median embed and trace time for each text size."""
    rows: list[dict[str, object]] = []
    for label, n_chars in sizes.items():
        plain = sample_text(n_chars, source)
        marked = _embed(plain)
        result = trace(marked, KEY, _lookup)
        if result.outcome is not Outcome.TRACED:
            raise RuntimeError(f"benchmark copy of {label} did not trace: {result.outcome}")
        rows.append(
            {
                "size": label,
                "plain_chars": len(plain),
                "words": len(plain.split()),
                "frames": result.valid,
                "runs": runs,
                "embed_ms": round(median_ms(lambda p=plain: _embed(p), runs), 3),
                "trace_ms": round(median_ms(lambda m=marked: trace(m, KEY, _lookup), runs), 3),
            }
        )
    return rows


def measure_overhead(plain: str, intervals: tuple[int, ...]) -> list[dict[str, object]]:
    """Characters and UTF-8 bytes added to ``plain`` for each repeat interval."""
    rows: list[dict[str, object]] = []
    plain_bytes = len(plain.encode("utf-8"))
    for interval in intervals:
        marked = _embed(plain, interval)
        added_chars = len(marked) - len(plain)
        added_bytes = len(marked.encode("utf-8")) - plain_bytes
        rows.append(
            {
                "repeat_every": interval,
                "plain_chars": len(plain),
                "frames": len(parse_frames(marked)[0]),
                "added_chars": added_chars,
                "added_bytes": added_bytes,
                "char_overhead_pct": round(100 * added_chars / len(plain), 1),
                "byte_overhead_pct": round(100 * added_bytes / plain_bytes, 1),
            }
        )
    return rows


def machine() -> dict[str, str]:
    return {
        "os": platform.platform(),
        "cpu": platform.processor() or platform.machine(),
        "logical_cpus": str(os.cpu_count()),
        "python": f"{platform.python_implementation()} {platform.python_version()}",
        "date": datetime.now(UTC).strftime("%Y-%m-%d"),
    }


def _write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _ms_label(value: float) -> str:
    """Three significant figures: 0.1 ms, 8.06 ms, 829 ms, 1.2 s."""
    if value >= 1000:
        return f"{value / 1000:.3g} s"
    return f"{value:.3g} ms"


def render_svg(rows: list[dict[str, object]]) -> str:
    """Log-log line chart of median embed and trace time against text size."""
    width, height = 720, 420
    left, right, top, bottom = 78, 124, 74, 58
    plot_w, plot_h = width - left - right, height - top - bottom
    xs = [math.log10(int(row["plain_chars"])) for row in rows]
    times = [float(row[key]) for row in rows for key in ("embed_ms", "trace_ms")]
    y_low = math.floor(math.log10(min(times)))
    y_high = math.ceil(math.log10(max(times)))
    # Fit the x domain to the data with a small inset so end markers are not clipped.
    x_low, x_high = min(xs) - 0.15, max(xs) + 0.15

    def x_at(chars: float) -> float:
        return left + plot_w * (math.log10(chars) - x_low) / max(x_high - x_low, 0.3)

    def y_at(ms: float) -> float:
        return top + plot_h * (1 - (math.log10(ms) - y_low) / max(y_high - y_low, 1))

    font = 'font-family="system-ui, -apple-system, Segoe UI, sans-serif"'
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t d">',
        '<title id="t">InkTrace embed and trace time by text size</title>',
        '<desc id="d">Median of repeated runs on a log-log scale. Both operations grow '
        "linearly with text size. Values are in bench.csv.</desc>",
        f'<rect width="100%" height="100%" fill="{SURFACE}"/>',
        f'<text x="{left}" y="28" {font} font-size="17" font-weight="600" fill="{TEXT}">'
        "Embed and trace time by text size</text>",
        f'<text x="{left}" y="48" {font} font-size="12" fill="{MUTED}">'
        f"Median of {rows[0]['runs']} timed runs, log-log scale, "
        f"repeat_every = {DEFAULT_INTERVAL}</text>",
    ]
    for power in range(y_low, y_high + 1):
        y = y_at(10**power)
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{left - 10}" y="{y + 4:.1f}" {font} font-size="12" fill="{MUTED}" '
            f'text-anchor="end">{_ms_label(10**power)}</text>'
        )
    for row in rows:
        x = x_at(int(row["plain_chars"]))
        parts.append(
            f'<text x="{x:.1f}" y="{top + plot_h + 22}" {font} font-size="12" fill="{MUTED}" '
            f'text-anchor="middle">{row["size"]}</text>'
        )
    parts.append(
        f'<text x="{left + plot_w / 2:.1f}" y="{height - 10}" {font} font-size="12" '
        f'fill="{MUTED}" text-anchor="middle">Text size (characters before embedding)</text>'
    )

    legend_x = left
    for key, name, color, shape in (
        ("embed_ms", "embed", EMBED_COLOR, "circle"),
        ("trace_ms", "trace", TRACE_COLOR, "square"),
    ):
        points = [(x_at(int(row["plain_chars"])), y_at(float(row[key]))) for row in rows]
        path = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        parts.append(
            f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
        )
        for x, y in points:
            parts.append(_marker(shape, x, y, color))
        # Direct label at the line end, in text ink with the value.
        end_x, end_y = points[-1]
        parts.append(
            f'<text x="{end_x + 10:.1f}" y="{end_y + 4:.1f}" {font} font-size="12" '
            f'fill="{TEXT}">{name} {_ms_label(float(rows[-1][key]))}</text>'
        )
        # Legend above the plot.
        parts.append(_marker(shape, legend_x + 6, 62, color))
        parts.append(
            f'<text x="{legend_x + 16}" y="66" {font} font-size="12" fill="{TEXT}">{name}</text>'
        )
        legend_x += 80
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _marker(shape: str, x: float, y: float, color: str) -> str:
    ring = f'stroke="{SURFACE}" stroke-width="2"'
    if shape == "circle":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{color}" {ring}/>'
    return f'<rect x="{x - 5:.1f}" y="{y - 5:.1f}" width="10" height="10" fill="{color}" {ring}/>'


def render_summary(
    timing: list[dict[str, object]], overhead: list[dict[str, object]], spec: dict[str, str]
) -> str:
    largest = timing[-1]
    per_mb = 1_000_000 / int(largest["plain_chars"])
    lines = [
        "# Performance benchmark results",
        "",
        "Generated by `python -m eval.bench`. Timings are medians of "
        f"{largest['runs']} runs (`time.perf_counter`) on the machine below; "
        "absolute numbers differ between machines, the trends do not.",
        "",
        f"- OS: {spec['os']}",
        f"- CPU: {spec['cpu']} ({spec['logical_cpus']} logical CPUs)",
        f"- Python: {spec['python']}",
        f"- Date: {spec['date']}",
        "",
        "## Speed",
        "",
        "Text is the demo memo repeated to size. Embedding uses the default "
        f"`repeat_every = {DEFAULT_INTERVAL}`. Trace time covers frame parsing and HMAC "
        "checks with an in-memory recipient lookup (no SQLite).",
        "",
        "| Size | Characters | Words | Frames | Embed (ms) | Trace (ms) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    lines += [
        f"| {row['size']} | {row['plain_chars']:,} | {row['words']:,} | {row['frames']:,} "
        f"| {float(row['embed_ms']):,.2f} | {float(row['trace_ms']):,.2f} |"
        for row in timing
    ]
    lines += [
        "",
        f"At {largest['size']}, embedding takes about "
        f"{float(largest['embed_ms']) * per_mb:,.0f} ms per MB and tracing about "
        f"{float(largest['trace_ms']) * per_mb:,.0f} ms per MB. "
        "Both grow linearly with text size (see [bench.svg](bench.svg)).",
        "",
        "## Size overhead",
        "",
        "Measured on [examples/memo.txt](../../examples/memo.txt). Each frame is 118 invisible "
        "characters (two WORD JOINER delimiters around 116 payload bits). Every one of them "
        "is 3 bytes in UTF-8, so a frame adds 354 bytes.",
        "",
        "| repeat_every | Frames | Added chars | Added bytes | Char overhead | Byte overhead |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    lines += [
        f"| {row['repeat_every']} | {row['frames']} | {row['added_chars']:,} "
        f"| {row['added_bytes']:,} | {row['char_overhead_pct']}% | {row['byte_overhead_pct']}% |"
        for row in overhead
    ]
    lines += [
        "",
        "The invisible characters do not change what a reader sees, but they do count towards "
        "message length limits and file size. Halving `repeat_every` roughly doubles the "
        "overhead; the [partial-leak study](partial_leak.md) shows what that buys.",
        "",
    ]
    return "\n".join(lines)


def run(out_dir: Path, sizes: dict[str, int], runs: int) -> dict[str, Path]:
    source = MEMO.read_text(encoding="utf-8")
    timing = time_sizes(source, sizes, runs)
    overhead = measure_overhead(source, INTERVALS)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "timing": out_dir / "bench.csv",
        "overhead": out_dir / "bench_overhead.csv",
        "plot": out_dir / "bench.svg",
        "summary": out_dir / "bench.md",
    }
    _write_csv(paths["timing"], timing)
    _write_csv(paths["overhead"], overhead)
    paths["plot"].write_text(render_svg(timing), encoding="utf-8", newline="\n")
    paths["summary"].write_text(
        render_summary(timing, overhead, machine()), encoding="utf-8", newline="\n"
    )
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.bench", description=__doc__)
    parser.add_argument("--runs", type=int, default=RUNS, help="timed runs per size")
    parser.add_argument("--out", default="eval/results", help="output directory")
    args = parser.parse_args(argv)
    if args.runs < 1:
        parser.error("--runs must be positive")
    for path in run(Path(args.out), SIZES, args.runs).values():
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
