"""Embedder invariants over a corpus of varied real-world texts (tests/fixtures)."""

import re
import warnings
from pathlib import Path

import pytest

from inktrace import zw
from inktrace.embed import embed
from inktrace.payload import parse_frames
from inktrace.trace import Outcome, trace

KEY = bytes(range(32))
DOC_ID, RECIPIENT_ID = 12, 5
FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.txt"))
INKTRACE_SYMBOLS = re.compile("[" + zw.ZERO + zw.ONE + zw.MARK + "]")
FRAME_RUN = re.compile(zw.MARK + "[" + zw.ZERO + zw.ONE + "]+" + zw.MARK)
URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)


def _corpus() -> list:
    cases = []
    for path in FIXTURES:
        text = path.read_text(encoding="utf-8")
        cases.append(pytest.param(text, id=path.stem))
        cases.append(pytest.param(text.replace("\n", "\r\n"), id=f"{path.stem}-crlf"))
    return cases


def _embed(text: str, repeat_every: int = 10) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # short_note has few gaps on purpose
        return embed(text, DOC_ID, RECIPIENT_ID, KEY, repeat_every=repeat_every)


def test_corpus_has_at_least_five_varied_texts() -> None:
    assert len(FIXTURES) >= 5


@pytest.mark.parametrize("text", _corpus())
def test_removing_frames_restores_the_exact_original(text: str) -> None:
    marked = _embed(text)

    assert INKTRACE_SYMBOLS.sub("", marked) == text
    # The original's own invisible characters (e.g. the ZWJ inside an emoji) are kept.
    assert marked.count("‍") == text.count("‍")


@pytest.mark.parametrize("text", _corpus())
def test_every_frame_is_complete_and_names_the_recipient(text: str) -> None:
    marked = _embed(text)

    payloads, broken = parse_frames(marked)
    assert broken == 0
    assert payloads
    assert {(p.doc_id, p.recipient_id) for p in payloads} == {(DOC_ID, RECIPIENT_ID)}

    result = trace(
        marked, KEY, lambda d, r: "Recipient" if (d, r) == (DOC_ID, RECIPIENT_ID) else None
    )
    assert result.outcome is Outcome.TRACED
    assert result.valid == len(payloads)


@pytest.mark.parametrize("text", _corpus())
def test_frames_sit_only_in_ascii_word_gaps(text: str) -> None:
    marked = _embed(text)

    for match in FRAME_RUN.finditer(marked):
        before = marked[match.start() - 2 : match.start()]
        after = marked[match.end()]
        assert before[-1] == " ", "frame must follow an ASCII space"
        assert 32 <= ord(before[0]) <= 126, "character before the gap must be ASCII"
        assert 32 <= ord(after) <= 126, "frame must not touch emoji, RTL text or line breaks"


@pytest.mark.parametrize("text", _corpus())
def test_urls_are_never_split_by_a_frame(text: str) -> None:
    marked = _embed(text)

    for url in URL.findall(text):
        assert url in marked


@pytest.mark.parametrize("text", _corpus())
def test_frames_repeat_through_longer_texts(text: str) -> None:
    gaps = len(re.findall(r"(?<=[ -~]) (?=[ -~])", text))
    payloads, _ = parse_frames(_embed(text, repeat_every=10))

    # First gap, last gap, and every 10th safe gap carry a frame.
    assert len(payloads) >= min(gaps, 2)
    if gaps >= 30:
        assert len(payloads) >= gaps // 10
