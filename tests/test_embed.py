import pytest

from inktrace.embed import embed
from inktrace.payload import parse_frames
from inktrace.zw import strip_zero_width

KEY = bytes(range(32))


@pytest.mark.parametrize(
    "text",
    [
        "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu",
        "Urdu متن stays intact while English gaps provide safe positions.",
        "Emoji 😀 must stay separate from ordinary ASCII word gaps here.",
        "code block style: print('hello world') still has ordinary readable words.",
        "first line has words\r\nsecond line has more words for a frame.",
    ],
)
def test_embed_preserves_original_visible_text(text: str) -> None:
    marked = embed(text, 7, 3, KEY, repeat_every=3)

    payloads, broken = parse_frames(marked)
    assert strip_zero_width(marked) == text
    assert broken == 0
    assert payloads
    assert {(payload.doc_id, payload.recipient_id) for payload in payloads} == {(7, 3)}


def test_embed_repeats_first_last_and_interval_gaps() -> None:
    text = " ".join(f"word{number}" for number in range(12))

    payloads, _ = parse_frames(embed(text, 1, 2, KEY, repeat_every=4))

    assert len(payloads) == 4


def test_short_text_warns_but_embeds() -> None:
    with pytest.warns(UserWarning, match="fewer safe gaps"):
        marked = embed("one two", 1, 1, KEY, repeat_every=40)

    assert len(parse_frames(marked)[0]) == 1


def test_embed_rejects_text_without_a_safe_gap() -> None:
    with pytest.raises(ValueError, match="no safe ASCII word gap"):
        embed("singleword", 1, 1, KEY)


def test_embed_needs_ascii_on_both_sides_of_a_gap() -> None:
    # Only the gap between "plain" and "words" has ASCII on both sides.
    text = "😀 متن plain words"

    marked = embed(text, 1, 1, KEY, repeat_every=1)

    assert marked.index("⁠") == text.index("words")
    assert strip_zero_width(marked) == text


def test_embed_skips_url_gaps() -> None:
    text = "Read https://example.test/a b before sharing this plain memo today"

    marked = embed(text, 1, 1, KEY, repeat_every=40)

    assert "https://example.test/a b" in strip_zero_width(marked)
    assert marked.index("https") < marked.index("\u2060")
