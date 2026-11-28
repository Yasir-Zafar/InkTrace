"""Local Flask interface for the InkTrace class demonstration.

The web layer deliberately depends on the small :class:`WebService` contract
instead of importing the SQLite store.  This keeps request handling separate
from persistence and lets the CLI wire the application to the production
embedder and store when those components are available.
"""

from __future__ import annotations

import hmac
import secrets
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from flask import Flask, abort, redirect, render_template, request, session, url_for

from inktrace.trace import TraceResult, explain
from inktrace.zw import reveal

DEFAULT_MAX_PASTE_CHARS = 200_000


@dataclass(frozen=True)
class WebDocument:
    """The document details needed by the document-picker page."""

    id: int
    title: str


@dataclass(frozen=True)
class WebRecipient:
    """The recipient details needed to issue and label a copy."""

    id: int
    name: str


@dataclass(frozen=True)
class WebCopy:
    """A watermarked copy returned after it is issued to a recipient."""

    recipient: WebRecipient
    text: str


class WebService(Protocol):
    """Backend operations used by the Flask interface.

    The eventual CLI integration should implement this adapter with the store,
    embedder and trace modules.  ``issue_copies`` is responsible for recording
    issued copies after it creates them.
    """

    def list_documents(self) -> Sequence[WebDocument]:
        """Return documents available to issue."""

    def list_recipients(self, doc_id: int) -> Sequence[WebRecipient]:
        """Return the recipients registered for ``doc_id``."""

    def issue_copies(self, doc_id: int, recipient_ids: Sequence[int]) -> Sequence[WebCopy]:
        """Create and persist one watermarked copy for every selected recipient."""

    def trace(self, text: str) -> TraceResult:
        """Trace a pasted leaked copy."""


def _parse_id(value: str | None, field: str) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        abort(400, f"{field} must be an integer")


def create_app(
    service: WebService,
    *,
    secret_key: str | bytes | None = None,
    max_paste_chars: int = DEFAULT_MAX_PASTE_CHARS,
) -> Flask:
    """Create the localhost-only InkTrace web application.

    ``service`` is injected so that Flask routes remain testable and do not
    duplicate database or cryptographic logic.  The command-line launcher must
    run the returned app with ``host="127.0.0.1"``.
    """
    if max_paste_chars < 1:
        raise ValueError("max_paste_chars must be positive")

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secret_key or secrets.token_urlsafe(32),
        MAX_PASTE_CHARS=max_paste_chars,
        # UTF-8 text can use up to four bytes per character.  The small form
        # allowance covers the CSRF token and checkbox fields.
        MAX_CONTENT_LENGTH=max_paste_chars * 4 + 4096,
    )

    def csrf_token() -> str:
        token = session.get("csrf_token")
        if token is None:
            token = secrets.token_urlsafe(32)
            session["csrf_token"] = token
        return token

    def require_csrf() -> None:
        supplied = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        if not expected or not hmac.compare_digest(supplied, expected):
            abort(400, "Invalid or missing form token")

    app.jinja_env.globals["csrf_token"] = csrf_token

    def documents_and_selection() -> tuple[list[WebDocument], WebDocument | None]:
        documents = list(service.list_documents())
        selected_id = request.values.get("doc_id")
        if selected_id is None:
            return documents, documents[0] if documents else None

        doc_id = _parse_id(selected_id, "doc_id")
        selected = next((document for document in documents if document.id == doc_id), None)
        if selected is None:
            abort(404, "Document not found")
        return documents, selected

    @app.get("/")
    def index():
        return redirect(url_for("embed"))

    @app.route("/embed", methods=["GET", "POST"])
    def embed():
        documents, selected_document = documents_and_selection()
        if selected_document is None:
            recipients = []
        else:
            recipients = list(service.list_recipients(selected_document.id))
        copies: list[WebCopy] = []
        error: str | None = None

        if request.method == "POST":
            require_csrf()
            if selected_document is None:
                abort(400, "Choose a document before issuing copies")

            available_ids = {recipient.id for recipient in recipients}
            selected_ids = [
                _parse_id(value, "recipient") for value in request.form.getlist("recipient")
            ]
            if not selected_ids:
                error = "Select at least one recipient."
            elif (
                len(set(selected_ids)) != len(selected_ids)
                or not set(selected_ids) <= available_ids
            ):
                abort(400, "Unknown recipient")
            else:
                copies = list(service.issue_copies(selected_document.id, selected_ids))

        show_revealed = request.values.get("reveal") == "on"
        return render_template(
            "embed.html",
            documents=documents,
            selected_document=selected_document,
            recipients=recipients,
            copies=copies,
            error=error,
            show_revealed=show_revealed,
            reveal=reveal,
        )

    @app.route("/trace", methods=["GET", "POST"])
    def trace_view():
        text = ""
        result: TraceResult | None = None
        error: str | None = None
        show_revealed = request.values.get("reveal") == "on"

        if request.method == "POST":
            require_csrf()
            text = request.form.get("text", "")
            if not text:
                error = "Paste the text you want to trace."
            elif len(text) > app.config["MAX_PASTE_CHARS"]:
                error = f"Pasted text must be at most {app.config['MAX_PASTE_CHARS']:,} characters."
            else:
                result = service.trace(text)

        return render_template(
            "trace.html",
            text=text,
            result=result,
            explanation=explain(result) if result is not None else None,
            error=error,
            show_revealed=show_revealed,
            reveal=reveal,
        )

    @app.errorhandler(413)
    def request_too_large(_error: object):
        return (
            render_template(
                "trace.html",
                text="",
                result=None,
                explanation=None,
                error=(
                    f"Pasted text is too large. The limit is "
                    f"{app.config['MAX_PASTE_CHARS']:,} characters."
                ),
                show_revealed=False,
                reveal=reveal,
            ),
            413,
        )

    return app
