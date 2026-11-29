import pytest
from eval import attacks

from inktrace import crypto, zw
from inktrace.payload import Payload, frame
from inktrace.trace import Outcome, trace

KEY = bytes(range(32))
DOC_ID = 7
RECIPIENT_A = 11
RECIPIENT_B = 12


def _watermarked_text(doc_id: int = DOC_ID, recipient_id: int = RECIPIENT_A) -> str:
    tag = crypto.make_tag(KEY, 1, doc_id, recipient_id)
    watermark = frame(Payload(1, doc_id, recipient_id, tag))
    return f"First paragraph {watermark} has a signed code.\n\nSecond paragraph remains readable."


def _lookup(doc_id: int, recipient_id: int) -> str | None:
    names = {(DOC_ID, RECIPIENT_A): "Amina", (DOC_ID, RECIPIENT_B): "Bilal"}
    return names.get((doc_id, recipient_id))


def test_strip_and_retype_remove_all_zero_width_characters() -> None:
    text = _watermarked_text()

    assert attacks.strip_all_zw(text) == zw.strip_zero_width(text)
    assert attacks.retype(text) == zw.strip_zero_width(text)


@pytest.mark.parametrize("attack", [attacks.nfc, attacks.nfkc, attacks.html_roundtrip])
def test_copy_style_attacks_preserve_a_valid_frame(attack) -> None:
    result = trace(attack(_watermarked_text()), KEY, _lookup)

    assert result.outcome is Outcome.TRACED
    assert result.hits[0].name == "Amina"


def test_partial_copy_uses_the_requested_window() -> None:
    assert attacks.partial_copy(0.4, 0.0)("abcdefghij") == "abcd"
    assert attacks.partial_copy(0.4, 1.0)("abcdefghij") == "ghij"


@pytest.mark.parametrize("frac, offset", [(0, 0), (1.1, 0), (0.5, -0.1), (0.5, 1.1)])
def test_partial_copy_rejects_invalid_fractions(frac: float, offset: float) -> None:
    with pytest.raises(ValueError):
        attacks.partial_copy(frac, offset)


def test_random_delete_is_reproducible() -> None:
    attack = attacks.random_delete(0.35, seed=99)

    assert attack("a long sample text") == attack("a long sample text")


def test_collapse_whitespace_and_shuffle_paragraphs_transform_text() -> None:
    assert attacks.collapse_whitespace(" a\n\t b ") == "a b"

    shuffled = attacks.shuffle_paragraphs("one\n\ntwo\n\nthree", seed=4)
    assert sorted(shuffled.split("\n\n")) == ["one", "three", "two"]
    assert shuffled != "one\n\ntwo\n\nthree"


def test_flipping_a_tag_bit_produces_tampering_without_a_name() -> None:
    result = trace(attacks.flip_bits_in_frame(_watermarked_text()), KEY, _lookup)

    assert result.outcome is Outcome.TAMPERED
    assert result.hits == []


def test_swapping_recipient_id_never_names_the_target() -> None:
    result = trace(attacks.swap_recipient_id(_watermarked_text(), RECIPIENT_B), KEY, _lookup)

    assert result.outcome is Outcome.TAMPERED
    assert result.hits == []


def test_transplant_keeps_the_source_document_identity() -> None:
    source = _watermarked_text(doc_id=9, recipient_id=5)
    source_name = "Source recipient"

    result = trace(
        attacks.transplant_frame("Target document", source),
        KEY,
        lambda document_id, recipient_id: (
            source_name if (document_id, recipient_id) == (9, 5) else None
        ),
    )

    assert result.outcome is Outcome.TRACED
    assert result.hits[0].doc_id == 9
    assert result.hits[0].name == source_name


def test_random_frame_does_not_trace() -> None:
    result = trace(attacks.random_frame("An ordinary message", seed=18), KEY, _lookup)

    assert result.outcome in {Outcome.TAMPERED, Outcome.NOT_FOUND}
    assert result.hits == []


def test_merging_two_copies_reports_collusion() -> None:
    merged = attacks.merge_two_copies(
        _watermarked_text(), _watermarked_text(recipient_id=RECIPIENT_B)
    )

    result = trace(merged, KEY, _lookup)

    assert result.outcome is Outcome.COLLUSION
    assert {hit.name for hit in result.hits} == {"Amina", "Bilal"}
