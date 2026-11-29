from pathlib import Path

import flask
import pytest
from eval.attacks import flip_bits_in_frame, merge_two_copies

from inktrace import crypto
from inktrace.cli import main
from inktrace.embed import embed
from inktrace.payload import parse_frames
from inktrace.store import Store
from inktrace.zw import strip_zero_width

MEMO = " ".join(f"word{number}" for number in range(120))


@pytest.fixture
def issued(tmp_path: Path) -> dict[str, Path]:
    """A database with one document, two recipients and their issued copies."""
    source = tmp_path / "memo.txt"
    source.write_text(MEMO, encoding="utf-8")
    roster = tmp_path / "recipients.csv"
    roster.write_text(
        "name,contact\nAmina,amina@example.test\nBilal,bilal@example.test\n", encoding="utf-8"
    )
    paths = {
        "source": source,
        "key": tmp_path / "key.hex",
        "db": tmp_path / "inktrace.db",
        "copies": tmp_path / "copies",
    }
    db = ["--db", str(paths["db"])]
    assert main(["keygen", "--out", str(paths["key"])]) == 0
    assert main([*db, "doc", "add", "--title", "Memo", "--file", str(source)]) == 0
    assert main([*db, "recipients", "add", "--doc", "1", "--from-csv", str(roster)]) == 0
    assert (
        main(
            [
                *db,
                "embed",
                "--doc",
                "1",
                "--file",
                str(source),
                "--key",
                str(paths["key"]),
                "--out-dir",
                str(paths["copies"]),
            ]
        )
        == 0
    )
    return paths


def _copy(paths: dict[str, Path], recipient_id: int) -> str:
    return next(paths["copies"].glob(f"1-{recipient_id}-*.txt")).read_text(encoding="utf-8")


def _trace(paths: dict[str, Path], text: str, capsys) -> tuple[int, str]:
    leak = paths["db"].parent / "leak.txt"
    leak.write_text(text, encoding="utf-8", newline="")
    capsys.readouterr()
    code = main(
        ["--db", str(paths["db"]), "trace", "--file", str(leak), "--key", str(paths["key"])]
    )
    return code, capsys.readouterr().out


def test_recipients_import_from_csv(issued: dict[str, Path]) -> None:
    with Store(issued["db"]) as store:
        assert store.recipients(1) == [
            (1, "Amina", "amina@example.test"),
            (2, "Bilal", "bilal@example.test"),
        ]
        issues = store.connection.execute("SELECT recipient_id FROM issued_copies").fetchall()
    assert sorted(issues) == [(1,), (2,)]
    assert sorted(path.name for path in issued["copies"].iterdir()) == [
        "1-1-Amina.txt",
        "1-2-Bilal.txt",
    ]


def test_trace_exit_code_traced(issued: dict[str, Path], capsys) -> None:
    code, out = _trace(issued, _copy(issued, 2), capsys)

    assert code == 0
    assert out.startswith("Leaked by: Bilal (doc 1, recipient 2")


def test_trace_exit_code_not_found(issued: dict[str, Path], capsys) -> None:
    code, out = _trace(issued, MEMO, capsys)

    assert code == 1
    assert "No watermark found." in out


def test_trace_exit_code_tampered(issued: dict[str, Path], capsys) -> None:
    text = _copy(issued, 1)
    for index in range(len(parse_frames(text)[0])):
        text = flip_bits_in_frame(text, frame_index=index)

    code, out = _trace(issued, text, capsys)

    assert code == 2
    assert "Possible tampering" in out
    assert "Amina" not in out


def test_trace_exit_code_collusion(issued: dict[str, Path], capsys) -> None:
    code, out = _trace(issued, merge_two_copies(_copy(issued, 1), _copy(issued, 2)), capsys)

    assert code == 3
    assert "possible collusion" in out
    assert "Amina" in out and "Bilal" in out


def test_trace_exit_code_unregistered_recipient(issued: dict[str, Path], capsys) -> None:
    key = crypto.load_key(str(issued["key"]))

    code, out = _trace(issued, embed(MEMO, 1, 9, key), capsys)

    assert code == 1
    assert "not in the database" in out


def test_trace_is_logged(issued: dict[str, Path], capsys) -> None:
    _trace(issued, _copy(issued, 1), capsys)
    _trace(issued, MEMO, capsys)

    with Store(issued["db"]) as store:
        rows = store.connection.execute("SELECT outcome FROM trace_log ORDER BY id").fetchall()
    assert rows == [("traced",), ("not_found",)]


def test_inspect_reports_frames_and_reveals_them(issued: dict[str, Path], capsys) -> None:
    capsys.readouterr()
    copy = next(issued["copies"].glob("1-1-*.txt"))

    assert main(["inspect", "--file", str(copy)]) == 0

    out = capsys.readouterr().out
    frames = len(parse_frames(_copy(issued, 1))[0])
    assert out.startswith(f"Complete frames: {frames}; damaged frames: 0")
    assert "​" not in out and "⁠" not in out


def test_strip_restores_plain_text(issued: dict[str, Path], tmp_path: Path) -> None:
    copy = next(issued["copies"].glob("1-1-*.txt"))
    out = tmp_path / "stripped.txt"

    assert main(["strip", "--file", str(copy), "--out", str(out)]) == 0

    assert out.read_text(encoding="utf-8") == MEMO
    assert strip_zero_width(_copy(issued, 1)) == MEMO


def test_recipients_add_needs_name_or_csv(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="--name or --from-csv"):
        main(["--db", str(tmp_path / "x.db"), "recipients", "add", "--doc", "1"])


def test_embed_refuses_document_without_recipients(tmp_path: Path) -> None:
    source = tmp_path / "memo.txt"
    source.write_text(MEMO, encoding="utf-8")
    key = tmp_path / "key.hex"
    db = ["--db", str(tmp_path / "inktrace.db")]
    main(["keygen", "--out", str(key)])
    main([*db, "doc", "add", "--title", "Memo", "--file", str(source)])

    with pytest.raises(ValueError, match="no recipients"):
        main(
            [
                *db,
                "embed",
                "--doc",
                "1",
                "--file",
                str(source),
                "--key",
                str(key),
                "--out-dir",
                str(tmp_path / "copies"),
            ]
        )


def test_web_command_binds_to_localhost_only(
    issued: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, object]] = []
    monkeypatch.setattr(flask.Flask, "run", lambda _app, **kwargs: calls.append(kwargs))

    assert (
        main(["--db", str(issued["db"]), "web", "--key", str(issued["key"]), "--port", "5050"]) == 0
    )

    assert calls == [{"host": "127.0.0.1", "port": 5050}]


def test_cli_end_to_end(tmp_path: Path, capsys) -> None:
    source = tmp_path / "memo.txt"
    source.write_text("one two three four five six seven eight nine ten", encoding="utf-8")
    key = tmp_path / "key.hex"
    db = tmp_path / "inktrace.db"
    copies = tmp_path / "copies"

    assert main(["keygen", "--out", str(key)]) == 0
    assert main(["--db", str(db), "doc", "add", "--title", "Demo", "--file", str(source)]) == 0
    assert main(["--db", str(db), "recipients", "add", "--doc", "1", "--name", "Amina"]) == 0
    assert (
        main(
            [
                "--db",
                str(db),
                "embed",
                "--doc",
                "1",
                "--file",
                str(source),
                "--key",
                str(key),
                "--out-dir",
                str(copies),
            ]
        )
        == 0
    )

    copy = next(copies.glob("*.txt"))
    assert main(["--db", str(db), "trace", "--file", str(copy), "--key", str(key)]) == 0
    assert "Leaked by: Amina" in capsys.readouterr().out
