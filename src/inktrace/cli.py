"""Command-line interface for issuing and tracing InkTrace copies."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from inktrace import crypto
from inktrace.embed import embed
from inktrace.store import Store
from inktrace.trace import Outcome, explain, trace
from inktrace.web import WebCopy, WebDocument, WebRecipient, create_app
from inktrace.zw import reveal, strip_zero_width


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _key(path: str) -> bytes:
    return crypto.load_key(path)


def _cmd_keygen(args: argparse.Namespace) -> int:
    crypto.save_key(crypto.generate_key(), args.out)
    print(f"Saved key to {args.out}")
    return 0


def _cmd_doc_add(args: argparse.Namespace) -> int:
    with Store(args.db) as store:
        document_id = store.create_document(args.title, _read(args.file))
    print(document_id)
    return 0


def _cmd_recipients_add(args: argparse.Namespace) -> int:
    with Store(args.db) as store:
        if args.from_csv:
            with open(args.from_csv, newline="", encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    store.add_recipient(args.doc, row["name"], row.get("contact", ""))
        else:
            store.add_recipient(args.doc, args.name, args.contact or "")
    return 0


def _cmd_embed(args: argparse.Namespace) -> int:
    text = _read(args.file)
    key = _key(args.key)
    output = Path(args.out_dir)
    output.mkdir(parents=True, exist_ok=True)
    with Store(args.db) as store:
        recipients = store.recipients(args.doc)
        if not recipients:
            raise ValueError("document has no recipients")
        for recipient_id, name, _contact in recipients:
            marked = embed(text, args.doc, recipient_id, key, args.repeat_every)
            safe_name = "".join(
                character if character.isalnum() else "_" for character in name
            ).strip("_")
            destination = output / f"{args.doc}-{recipient_id}-{safe_name}.txt"
            destination.write_text(marked, encoding="utf-8", newline="")
            store.record_issue(args.doc, recipient_id, marked)
            print(destination)
    return 0


def _cmd_trace(args: argparse.Namespace) -> int:
    with Store(args.db) as store:
        result = trace(_read(args.file), _key(args.key), store.lookup_recipient)
        store.log_trace(result.outcome.value, {"valid": result.valid, "invalid": result.invalid})
    print(explain(result))
    return {
        Outcome.TRACED: 0,
        Outcome.NOT_FOUND: 1,
        Outcome.TAMPERED: 2,
        Outcome.COLLUSION: 3,
        Outcome.UNREGISTERED: 1,
    }[result.outcome]


def _cmd_inspect(args: argparse.Namespace) -> int:
    text = _read(args.file)
    from inktrace.payload import parse_frames

    frames, broken = parse_frames(text)
    print(f"Complete frames: {len(frames)}; damaged frames: {broken}")
    print(reveal(text))
    return 0


def _cmd_strip(args: argparse.Namespace) -> int:
    Path(args.out).write_text(strip_zero_width(_read(args.file)), encoding="utf-8", newline="")
    return 0


class _WebService:
    def __init__(self, db: str, key: bytes) -> None:
        self.store = Store(db)
        self.key = key

    def list_documents(self) -> list[WebDocument]:
        return [WebDocument(identifier, title) for identifier, title in self.store.documents()]

    def list_recipients(self, doc_id: int) -> list[WebRecipient]:
        return [
            WebRecipient(identifier, name) for identifier, name, _ in self.store.recipients(doc_id)
        ]

    def issue_copies(self, doc_id: int, recipient_ids: list[int]) -> list[WebCopy]:
        row = self.store.connection.execute(
            "SELECT plain_text FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
        if row is None:
            raise ValueError("document not found")
        recipients = {recipient.id: recipient for recipient in self.list_recipients(doc_id)}
        copies = []
        for recipient_id in recipient_ids:
            recipient = recipients[recipient_id]
            marked = embed(str(row[0]), doc_id, recipient_id, self.key)
            self.store.record_issue(doc_id, recipient_id, marked)
            copies.append(WebCopy(recipient, marked))
        return copies

    def trace(self, text: str):
        result = trace(text, self.key, self.store.lookup_recipient)
        self.store.log_trace(
            result.outcome.value, {"valid": result.valid, "invalid": result.invalid}
        )
        return result


def _cmd_web(args: argparse.Namespace) -> int:
    service = _WebService(args.db, _key(args.key))
    create_app(service).run(host="127.0.0.1", port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="inktrace")
    parser.add_argument("--db", default="inktrace.db")
    sub = parser.add_subparsers(dest="command", required=True)

    keygen = sub.add_parser("keygen")
    keygen.add_argument("--out", required=True)
    keygen.set_defaults(handler=_cmd_keygen)

    doc = sub.add_parser("doc").add_subparsers(dest="doc_command", required=True)
    add_doc = doc.add_parser("add")
    add_doc.add_argument("--title", required=True)
    add_doc.add_argument("--file", required=True)
    add_doc.set_defaults(handler=_cmd_doc_add)

    recipients = sub.add_parser("recipients").add_subparsers(
        dest="recipients_command", required=True
    )
    add_recipient = recipients.add_parser("add")
    add_recipient.add_argument("--doc", type=int, required=True)
    add_recipient.add_argument("--name")
    add_recipient.add_argument("--contact")
    add_recipient.add_argument("--from-csv")
    add_recipient.set_defaults(handler=_cmd_recipients_add)

    issue = sub.add_parser("embed")
    issue.add_argument("--doc", type=int, required=True)
    issue.add_argument("--file", required=True)
    issue.add_argument("--key", required=True)
    issue.add_argument("--out-dir", required=True)
    issue.add_argument("--repeat-every", type=int, default=40)
    issue.set_defaults(handler=_cmd_embed)

    find = sub.add_parser("trace")
    find.add_argument("--file", required=True)
    find.add_argument("--key", required=True)
    find.set_defaults(handler=_cmd_trace)

    inspect = sub.add_parser("inspect")
    inspect.add_argument("--file", required=True)
    inspect.set_defaults(handler=_cmd_inspect)

    strip = sub.add_parser("strip")
    strip.add_argument("--file", required=True)
    strip.add_argument("--out", required=True)
    strip.set_defaults(handler=_cmd_strip)

    web = sub.add_parser("web")
    web.add_argument("--key", required=True)
    web.add_argument("--port", type=int, default=5000)
    web.set_defaults(handler=_cmd_web)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "recipients" and not args.from_csv and not args.name:
        raise SystemExit("recipients add needs --name or --from-csv")
    return args.handler(args)
