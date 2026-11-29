import csv
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import pytest
from eval import bench

from inktrace.payload import BITS

FRAME_CHARS = BITS + 2  # payload bits plus the two WORD JOINER delimiters


def test_sample_text_has_requested_size_and_ends_on_a_word() -> None:
    text = bench.sample_text(5_000, "alpha beta gamma.\n\nDelta epsilon.")

    assert 4_900 < len(text) <= 5_000
    assert not text.endswith(" ")


def test_overhead_matches_frame_size() -> None:
    memo = bench.MEMO.read_text(encoding="utf-8")

    rows = bench.measure_overhead(memo, (10, 40))

    for row in rows:
        assert row["added_chars"] == row["frames"] * FRAME_CHARS
        # U+200B, U+200C and U+2060 are three bytes each in UTF-8.
        assert row["added_bytes"] == 3 * row["added_chars"]
    assert rows[0]["frames"] > rows[1]["frames"]


def test_run_writes_all_outputs(tmp_path: Path) -> None:
    paths = bench.run(tmp_path, {"1 KB": 1_000, "4 KB": 4_000}, runs=1)

    with paths["timing"].open(encoding="utf-8") as handle:
        timing = list(csv.DictReader(handle))
    assert [row["size"] for row in timing] == ["1 KB", "4 KB"]
    assert all(float(row["embed_ms"]) > 0 and float(row["trace_ms"]) > 0 for row in timing)

    with paths["overhead"].open(encoding="utf-8") as handle:
        overhead = list(csv.DictReader(handle))
    assert [int(row["repeat_every"]) for row in overhead] == list(bench.INTERVALS)

    svg = ElementTree.parse(paths["plot"]).getroot()  # noqa: S314 - file we just generated
    assert svg.tag.endswith("svg")
    summary = paths["summary"].read_text(encoding="utf-8")
    assert "| 1 KB |" in summary and "## Size overhead" in summary


def test_main_rejects_non_positive_runs(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        bench.main(["--runs", "0", "--out", str(tmp_path)])
