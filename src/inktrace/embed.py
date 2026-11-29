"""Embed complete signed InkTrace frames into safe ASCII word gaps."""

from __future__ import annotations

import re
import warnings

from inktrace import crypto
from inktrace.payload import VERSION, Payload, frame

_URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)


def _safe_gap_positions(text: str) -> list[int]:
    """Return positions just after ASCII spaces between printable ASCII text.

    Restricting placements to ASCII avoids changing the shaping or direction of
    emoji and RTL text. A mark is not placed inside a URL because URLs often
    pass through normalizers and are visually sensitive.
    """
    forbidden = set()
    for match in _URL_RE.finditer(text):
        forbidden.update(range(match.start(), match.end() + 1))

    return [
        index + 1
        for index, character in enumerate(text[:-1])
        if character == " "
        and index > 0
        and index + 1 not in forbidden
        and 32 <= ord(text[index - 1]) <= 126
        and 32 <= ord(text[index + 1]) <= 126
    ]


def _placement_positions(gaps: list[int], repeat_every: int) -> list[int]:
    """Choose first, last, and each repeat interval without duplicate gaps."""
    selected = {gaps[0], gaps[-1]}
    selected.update(gaps[index] for index in range(repeat_every - 1, len(gaps), repeat_every))
    return sorted(selected)


def embed(
    text: str,
    doc_id: int,
    recipient_id: int,
    key: bytes,
    repeat_every: int = 40,
) -> str:
    """Return ``text`` with repeated, whole signed frames inserted.

    If fewer gaps exist than the requested interval, a frame is still inserted
    and callers receive a warning. No gap is silently manufactured because the
    result must strip back to the exact original text.
    """
    if repeat_every < 1:
        raise ValueError("repeat_every must be positive")

    gaps = _safe_gap_positions(text)
    if not gaps:
        raise ValueError("text has no safe ASCII word gap for an InkTrace frame")
    if len(gaps) < repeat_every:
        warnings.warn(
            "text has fewer safe gaps than repeat_every; embedding at least one frame",
            UserWarning,
            stacklevel=2,
        )

    tag = crypto.make_tag(key, VERSION, doc_id, recipient_id)
    encoded = frame(Payload(VERSION, doc_id, recipient_id, tag))
    positions = set(_placement_positions(gaps, repeat_every))
    return "".join(
        character + (encoded if index + 1 in positions else "")
        for index, character in enumerate(text)
    )
