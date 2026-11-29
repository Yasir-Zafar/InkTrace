"""Measure whether random word snippets retain a complete valid frame."""

# ruff: noqa: E501 - SVG element literals are intentionally kept as whole tags.

from __future__ import annotations

import csv
import random
from pathlib import Path

from inktrace.crypto import generate_key
from inktrace.embed import embed
from inktrace.trace import Outcome, trace

INTERVALS = (10, 20, 40, 80)
LENGTHS = (10, 20, 40, 60, 80, 120, 160, 240)
TRIALS = 200
SEED = 20261129


def _snippet(words: list[str], length: int, rng: random.Random) -> str:
    start = rng.randrange(0, len(words) - length + 1)
    return " ".join(words[start : start + length])


def _svg(rows: list[dict[str, int]]) -> str:
    width, height, left, bottom = 760, 460, 65, 55
    plot_width, plot_height = width - left - 25, height - 35 - bottom
    colors = {10: "#1e5aa8", 20: "#198754", 40: "#c27b00", 80: "#c53030"}
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="65" y="24" font-family="sans-serif" font-size="18" font-weight="bold">Partial-leak trace survival</text>',
    ]
    for value in range(0, 101, 25):
        y = 35 + plot_height * (1 - value / 100)
        parts += [
            f'<line x1="{left}" y1="{y:.1f}" x2="{width - 25}" y2="{y:.1f}" stroke="#d9e1ea"/>',
            f'<text x="18" y="{y + 4:.1f}" font-family="sans-serif" font-size="12">{value}%</text>',
        ]
    for interval in INTERVALS:
        points = []
        for row in [item for item in rows if item["repeat_every"] == interval]:
            x = left + plot_width * (row["snippet_words"] - min(LENGTHS)) / (
                max(LENGTHS) - min(LENGTHS)
            )
            y = 35 + plot_height * (1 - row["trace_rate"] / 100)
            points.append(f"{x:.1f},{y:.1f}")
        parts.append(
            f'<polyline points="{" ".join(points)}" fill="none" stroke="{colors[interval]}" stroke-width="3"/>'
        )
        parts.append(
            f'<text x="{width - 135}" y="{55 + INTERVALS.index(interval) * 20}" font-family="sans-serif" font-size="12" fill="{colors[interval]}">R={interval}</text>'
        )
    parts.append(
        f'<text x="{width / 2 - 55}" y="{height - 12}" font-family="sans-serif" font-size="12">Snippet length (words)</text></svg>'
    )
    return "\n".join(parts)


def main() -> None:
    plain = Path("examples/memo.txt").read_text(encoding="utf-8")
    key = generate_key()
    rows: list[dict[str, int]] = []
    for interval in INTERVALS:
        marked_words = embed(plain, 1, 1, key, repeat_every=interval).split(" ")
        for length in LENGTHS:
            rng = random.Random(SEED + interval * 1000 + length)  # noqa: S311 - repeatable experiment
            traced = sum(
                trace(_snippet(marked_words, length, rng), key, lambda _d, _r: "Demo").outcome
                is Outcome.TRACED
                for _ in range(TRIALS)
            )
            rows.append(
                {
                    "repeat_every": interval,
                    "snippet_words": length,
                    "traced": traced,
                    "trials": TRIALS,
                    "trace_rate": round(100 * traced / TRIALS),
                }
            )
    output = Path("eval/results")
    output.mkdir(parents=True, exist_ok=True)
    with (output / "partial_leak.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    (output / "partial_leak.svg").write_text(_svg(rows), encoding="utf-8")
    reliable = [row for row in rows if row["trace_rate"] >= 95]
    summary = [
        "# Partial-leak survival results",
        "",
        "200 random snippets per configuration.",
        "",
        "| Repeat interval | Smallest >=95% snippet |",
        "|---:|---:|",
    ]
    for interval in INTERVALS:
        length = next(
            (row["snippet_words"] for row in reliable if row["repeat_every"] == interval),
            "not reached",
        )
        summary.append(f"| {interval} | {length} words |")
    (output / "partial_leak.md").write_text("\n".join(summary) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
