import csv
from pathlib import Path

import pytest
from eval import platform_check

from inktrace import zw
from inktrace.payload import parse_frames


@pytest.fixture
def kit(tmp_path: Path) -> Path:
    path = tmp_path / "kit"
    platform_check.make_kit(path, ("good", "strips", "unused"))
    return path


def test_make_kit_gives_each_channel_its_own_recipient(kit: Path) -> None:
    sent = {
        name.stem: parse_frames(name.read_text(encoding="utf-8"))[0]
        for name in (kit / "send").glob("*.txt")
    }

    assert set(sent) == {
        f"{c}-{k}" for c in ("good", "strips", "unused") for k in ("full", "partial")
    }
    assert all(frames for frames in sent.values())
    assert {frames[0].recipient_id for name, frames in sent.items() if "full" in name} == {1, 2, 3}
    assert all(path.read_text(encoding="utf-8") == "" for path in (kit / "returned").glob("*"))


def test_check_kit_reports_survival_per_symbol(kit: Path, capsys) -> None:
    for kind in ("full", "partial"):
        sent = (kit / "send" / f"good-{kind}.txt").read_text(encoding="utf-8")
        (kit / "returned" / f"good-{kind}.txt").write_text(
            sent.replace("\n", "\r\n"), encoding="utf-8", newline=""
        )
        stripped = (kit / "send" / f"strips-{kind}.txt").read_text(encoding="utf-8")
        (kit / "returned" / f"strips-{kind}.txt").write_text(
            stripped.replace(zw.ZERO, ""), encoding="utf-8", newline=""
        )
    out = kit / "platforms.csv"

    assert platform_check.main(["check", "--kit", str(kit), "--out", str(out)]) == 0

    with out.open(encoding="utf-8") as handle:
        rows = {(row["channel"], row["copy"]): row for row in csv.DictReader(handle)}
    assert set(rows) == {(c, k) for c in ("good", "strips") for k in ("full", "partial")}
    good, strips = rows[("good", "full")], rows[("strips", "full")]
    assert good["outcome"] == "traced" and good["named"] == good["expected"]
    assert good["valid_frames"] == good["frames_sent"]
    assert strips["outcome"] == "tampered" and strips["named"] == ""
    assert strips["zwsp_returned"] == "0" and strips["zwnj_returned"] == strips["zwnj_sent"]
    assert strips["visible_text_same"] == "True"
    assert "U+200B kept 0/" in capsys.readouterr().out


def test_check_without_results_fails(kit: Path) -> None:
    assert platform_check.main(["check", "--kit", str(kit)]) == 1


def test_make_refuses_to_overwrite_a_kit(kit: Path) -> None:
    with pytest.raises(SystemExit):
        platform_check.main(["make", "--kit", str(kit)])
