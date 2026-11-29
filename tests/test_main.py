import runpy
import sys
from pathlib import Path

import pytest

from inktrace import crypto


def test_python_dash_m_runs_the_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    key = tmp_path / "key.hex"
    monkeypatch.setattr(sys, "argv", ["inktrace", "keygen", "--out", str(key)])

    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("inktrace", run_name="__main__")

    assert exit_info.value.code == 0
    assert len(crypto.load_key(str(key))) == 32
    assert "Saved key" in capsys.readouterr().out
