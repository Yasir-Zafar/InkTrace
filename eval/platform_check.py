"""Build and check kits for the manual platform tests (C32).

    python -m eval.platform_check make --kit .platform-test
    # Paste each send/ file through its app, copy the result back out and
    # save it in the matching returned/ file. Then:
    python -m eval.platform_check check --kit .platform-test --out eval/results/platforms.csv

Each channel gets a different recipient's copy, so a mix-up shows in the result.
The kit holds a throwaway key and database: keep it out of git.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

from inktrace import crypto, zw
from inktrace.embed import embed
from inktrace.payload import parse_frames
from inktrace.store import Store
from inktrace.trace import trace

ROOT = Path(__file__).resolve().parents[1]
MEMO = ROOT / "examples" / "memo.txt"
RECIPIENTS = ROOT / "examples" / "recipients.csv"
CHANNELS = ("whatsapp", "gmail", "gdocs", "word")
SYMBOLS = {"zwsp": zw.ZERO, "zwnj": zw.ONE, "wj": zw.MARK}
PARTIAL_MIN_WORDS = 40


def _partial(copy: str) -> str:
    """The first body paragraph of 40+ words that holds a whole frame.

    The memo's first two blocks (title and fictional-memo notice) are skipped.
    """
    for paragraph in copy.split("\n\n")[2:]:
        if len(paragraph.split()) >= PARTIAL_MIN_WORDS and parse_frames(paragraph)[0]:
            return paragraph
    raise ValueError("no paragraph carries a complete frame")


def make_kit(kit: Path, channels: tuple[str, ...] = CHANNELS) -> None:
    """Create key, database, one copy per channel, and empty files for the results."""
    (kit / "send").mkdir(parents=True, exist_ok=True)
    (kit / "returned").mkdir(parents=True, exist_ok=True)
    key = crypto.generate_key()
    crypto.save_key(key, str(kit / "key.hex"))
    plain = MEMO.read_text(encoding="utf-8")
    with Store(kit / "inktrace.db") as store:
        doc_id = store.create_document("Project Lighthouse (platform tests)", plain)
        with RECIPIENTS.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                store.add_recipient(doc_id, row["name"], row["contact"])
        recipients = store.recipients(doc_id)
        if len(channels) > len(recipients):
            raise ValueError("more channels than recipients")
        for channel, (recipient_id, _name, _contact) in zip(channels, recipients, strict=False):
            copy = embed(plain, doc_id, recipient_id, key)
            store.record_issue(doc_id, recipient_id, copy)
            for kind, text in (("full", copy), ("partial", _partial(copy))):
                name = f"{channel}-{kind}.txt"
                (kit / "send" / name).write_text(text, encoding="utf-8", newline="")
                returned = kit / "returned" / name
                if not returned.exists():
                    returned.write_text("", encoding="utf-8")


def _visible(text: str) -> str:
    return re.sub(r"\s+", " ", zw.strip_zero_width(text)).strip()


def check_kit(kit: Path) -> list[dict[str, object]]:
    """Trace every non-empty returned file and compare it with what was sent."""
    key = crypto.load_key(str(kit / "key.hex"))
    rows: list[dict[str, object]] = []
    with Store(kit / "inktrace.db") as store:
        for returned in sorted((kit / "returned").glob("*.txt")):
            text = returned.read_text(encoding="utf-8")
            sent_path = kit / "send" / returned.name
            if not text.strip() or not sent_path.exists():
                continue
            sent = sent_path.read_text(encoding="utf-8")
            sent_frames = parse_frames(sent)[0]
            expected = store.lookup_recipient(sent_frames[0].doc_id, sent_frames[0].recipient_id)
            result = trace(text, key, store.lookup_recipient)
            channel, _, kind = returned.stem.partition("-")
            row: dict[str, object] = {
                "channel": channel,
                "copy": kind,
                "expected": expected,
                "outcome": result.outcome.value,
                "named": "; ".join(hit.name or "?" for hit in result.hits),
                "frames_sent": len(sent_frames),
                "valid_frames": result.valid,
                "invalid_frames": result.invalid,
                "damaged_frames": result.broken,
            }
            for label, symbol in SYMBOLS.items():
                row[f"{label}_sent"] = sent.count(symbol)
                row[f"{label}_returned"] = text.count(symbol)
            row["visible_text_same"] = _visible(sent) == _visible(text)
            rows.append(row)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m eval.platform_check", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("make", help="create a new test kit")
    make.add_argument("--kit", default=".platform-test")
    make.add_argument("--channels", nargs="+", default=list(CHANNELS))
    check = sub.add_parser("check", help="trace the returned files")
    check.add_argument("--kit", default=".platform-test")
    check.add_argument("--out", help="CSV file for the results")
    args = parser.parse_args(argv)

    kit = Path(args.kit)
    if args.command == "make":
        if (kit / "key.hex").exists():
            parser.error(f"{kit} already has a kit; pick another --kit")
        make_kit(kit, tuple(args.channels))
        print(f"Kit ready: send files in {kit / 'send'}, paste results into {kit / 'returned'}")
        return 0

    rows = check_kit(kit)
    if not rows:
        print("No returned files to check yet.", file=sys.stderr)
        return 1
    for row in rows:
        print(
            f"{row['channel']:>9} {row['copy']:<7} {row['outcome']:<10} "
            f"{row['valid_frames']}/{row['frames_sent']} valid frames, "
            f"U+200B kept {row['zwsp_returned']}/{row['zwsp_sent']}"
        )
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
