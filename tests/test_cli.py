from pathlib import Path

from inktrace.cli import main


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
