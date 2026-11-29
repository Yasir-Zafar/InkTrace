"""Deterministic text transformations used to evaluate InkTrace.

All single-copy attacks return text and never need access to the signing key.
Factories accept a seed so a result can be reproduced exactly by the eventual
CSV runner.  The module does not make any claim that a transformation models a
particular application perfectly; manual platform tests record that separately.
"""

from __future__ import annotations

import html
import random
import re
import unicodedata
from collections.abc import Callable
from html.parser import HTMLParser

from inktrace import zw
from inktrace.payload import BITS

TextAttack = Callable[[str], str]

_FRAME_RE = re.compile(
    re.escape(zw.MARK) + "[" + re.escape(zw.ZERO + zw.ONE) + f"]{{{BITS}}}" + re.escape(zw.MARK)
)
_RECIPIENT_START = 4 + 32
_RECIPIENT_END = _RECIPIENT_START + 16
_TAG_START = _RECIPIENT_END


class _TextExtractor(HTMLParser):
    """Small stdlib equivalent of reading a parsed element's text content."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    @property
    def text(self) -> str:
        return "".join(self.parts)


def strip_all_zw(text: str) -> str:
    """Simulate an informed attacker removing zero-width characters."""
    return zw.strip_zero_width(text)


def nfc(text: str) -> str:
    """Pass text through NFC normalisation."""
    return unicodedata.normalize("NFC", text)


def nfkc(text: str) -> str:
    """Pass text through NFKC normalisation."""
    return unicodedata.normalize("NFKC", text)


def collapse_whitespace(text: str) -> str:
    """Replace every run of Unicode whitespace with a single ASCII space."""
    return re.sub(r"\s+", " ", text).strip()


def partial_copy(frac: float, offset: float = 0.0) -> TextAttack:
    """Return an attack that copies a fraction of text beginning at an offset.

    Both values are fractions in the inclusive range 0 to 1.  ``offset`` is
    measured within the range of valid starting positions, so ``offset=1``
    selects the latest possible snippet rather than an empty suffix.
    """
    if not 0 < frac <= 1:
        raise ValueError("frac must be greater than 0 and at most 1")
    if not 0 <= offset <= 1:
        raise ValueError("offset must be between 0 and 1")

    def attack(text: str) -> str:
        if not text:
            return text
        length = max(1, round(len(text) * frac))
        start = round((len(text) - length) * offset)
        return text[start : start + length]

    return attack


def random_delete(p: float, *, seed: int = 0) -> TextAttack:
    """Return a reproducible attack that independently deletes characters."""
    if not 0 <= p <= 1:
        raise ValueError("p must be between 0 and 1")

    def attack(text: str) -> str:
        rng = random.Random(seed)  # noqa: S311 - deterministic attack simulation
        return "".join(character for character in text if rng.random() >= p)

    return attack


def retype(text: str) -> str:
    """Model manual retyping, which cannot reproduce hidden code points."""
    return strip_all_zw(text)


def shuffle_paragraphs(text: str, *, seed: int = 0) -> str:
    """Reorder paragraphs separated by one or more blank lines."""
    paragraphs = re.split(r"\r?\n\s*\r?\n", text)
    if len(paragraphs) < 2:
        return text
    rng = random.Random(seed)  # noqa: S311 - deterministic attack simulation
    rng.shuffle(paragraphs)
    return "\n\n".join(paragraphs)


def html_roundtrip(text: str) -> str:
    """Escape pasted text into HTML, parse it, then extract its text content."""
    parser = _TextExtractor()
    parser.feed(f"<div>{html.escape(text)}</div>")
    parser.close()
    return parser.text


def _frames(text: str) -> list[re.Match[str]]:
    return list(_FRAME_RE.finditer(text))


def _replace_frame_data(text: str, match: re.Match[str], data: str) -> str:
    return text[: match.start() + 1] + data + text[match.end() - 1 :]


def flip_bits_in_frame(text: str, *, frame_index: int = 0, bit_index: int = _TAG_START) -> str:
    """Flip one data bit in a whole frame, defaulting to the first tag bit."""
    frames = _frames(text)
    if not frames:
        return text
    if not 0 <= frame_index < len(frames):
        raise ValueError("frame_index is out of range")
    if not 0 <= bit_index < BITS:
        raise ValueError("bit_index is out of range")

    match = frames[frame_index]
    data = match.group()[1:-1]
    replacement = zw.ONE if data[bit_index] == zw.ZERO else zw.ZERO
    changed = data[:bit_index] + replacement + data[bit_index + 1 :]
    return _replace_frame_data(text, match, changed)


def swap_recipient_id(text: str, recipient_id: int | None = None, *, frame_index: int = 0) -> str:
    """Change a frame's recipient field without recomputing its HMAC tag."""
    if recipient_id is not None and not 0 <= recipient_id < 2**16:
        raise ValueError("recipient_id is out of range")

    frames = _frames(text)
    if not frames:
        return text
    if not 0 <= frame_index < len(frames):
        raise ValueError("frame_index is out of range")

    match = frames[frame_index]
    bits = zw.zw_to_bits(match.group()[1:-1])
    original = int(bits[_RECIPIENT_START:_RECIPIENT_END], 2)
    replacement = original ^ 1 if recipient_id is None else recipient_id
    changed = bits[:_RECIPIENT_START] + format(replacement, "016b") + bits[_RECIPIENT_END:]
    return _replace_frame_data(text, match, zw.bits_to_zw(changed))


def transplant_frame(text: str, other_document: str, *, frame_index: int = 0) -> str:
    """Append a complete frame copied from another document, if it has one."""
    frames = _frames(other_document)
    if not frames:
        return text
    if not 0 <= frame_index < len(frames):
        raise ValueError("frame_index is out of range")
    separator = " " if text else ""
    return text + separator + frames[frame_index].group()


def random_frame(text: str, *, seed: int = 0) -> str:
    """Append a randomly guessed but well-framed zero-width payload."""
    rng = random.Random(seed)  # noqa: S311 - deterministic attack simulation
    bits = "".join(rng.choice("01") for _ in range(BITS))
    guessed = zw.MARK + zw.bits_to_zw(bits) + zw.MARK
    separator = " " if text else ""
    return text + separator + guessed


def merge_two_copies(first: str, second: str) -> str:
    """Combine two leaked copies so both recipients' full frames survive."""
    return first + "\n\n" + second


DEFAULT_ATTACKS: dict[str, TextAttack] = {
    "strip_all_zw": strip_all_zw,
    "nfc": nfc,
    "nfkc": nfkc,
    "collapse_whitespace": collapse_whitespace,
    "partial_copy_start_half": partial_copy(0.5),
    "partial_copy_end_half": partial_copy(0.5, 1.0),
    "random_delete_10pct": random_delete(0.1),
    "retype": retype,
    "shuffle_paragraphs": shuffle_paragraphs,
    "html_roundtrip": html_roundtrip,
    "flip_bits_in_frame": flip_bits_in_frame,
    "swap_recipient_id": swap_recipient_id,
    "random_frame": random_frame,
}
