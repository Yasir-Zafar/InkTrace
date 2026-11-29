from collections.abc import Sequence

import pytest

from inktrace.trace import Hit, Outcome, TraceResult
from inktrace.web import WebCopy, WebDocument, WebRecipient, create_app
from inktrace.zw import MARK, ZERO


class FakeWebService:
    def __init__(self, result: TraceResult | None = None) -> None:
        self.documents = [WebDocument(7, "Board meeting notes")]
        self.recipients = [WebRecipient(1, "Amina"), WebRecipient(2, "Bilal")]
        self.result = result or TraceResult(Outcome.NOT_FOUND)
        self.issued: tuple[int, tuple[int, ...]] | None = None

    def list_documents(self) -> Sequence[WebDocument]:
        return self.documents

    def list_recipients(self, doc_id: int) -> Sequence[WebRecipient]:
        assert doc_id == 7
        return self.recipients

    def issue_copies(self, doc_id: int, recipient_ids: Sequence[int]) -> Sequence[WebCopy]:
        self.issued = (doc_id, tuple(recipient_ids))
        return [
            WebCopy(
                recipient=next(
                    recipient for recipient in self.recipients if recipient.id == recipient_id
                ),
                text=f"Confidential notes {MARK}{ZERO}",
            )
            for recipient_id in recipient_ids
        ]

    def trace(self, text: str) -> TraceResult:
        self.last_traced = text
        return self.result


@pytest.fixture
def service() -> FakeWebService:
    return FakeWebService(TraceResult(Outcome.TRACED, [Hit(7, 1, "Amina", 2)]))


@pytest.fixture
def app(service: FakeWebService):
    app = create_app(service, max_paste_chars=100)
    app.config.update(TESTING=True)
    return app


def _csrf_token(client) -> str:
    client.get("/embed")
    with client.session_transaction() as session:
        return session["csrf_token"]


def test_embed_page_lists_documents_and_recipients(app) -> None:
    response = app.test_client().get("/embed")

    assert response.status_code == 200
    assert "Board meeting notes" in response.get_data(as_text=True)
    assert "Amina" in response.get_data(as_text=True)


def test_embed_post_requires_csrf(app) -> None:
    response = app.test_client().post("/embed", data={"doc_id": "7", "recipient": "1"})

    assert response.status_code == 400


def test_embed_post_returns_copy_with_hidden_characters(app, service: FakeWebService) -> None:
    client = app.test_client()
    response = client.post(
        "/embed",
        data={"csrf_token": _csrf_token(client), "doc_id": "7", "recipient": "1"},
    )

    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert service.issued == (7, (1,))
    assert f"Confidential notes {MARK}{ZERO}" in body
    assert "Copy watermarked text" in body
    assert "&lt;WJ&gt;&lt;ZWSP&gt;" in body


def test_embed_page_autoescapes_document_titles(app, service: FakeWebService) -> None:
    service.documents = [WebDocument(7, "<script>alert('xss')</script>")]

    body = app.test_client().get("/embed").get_data(as_text=True)

    assert "<script>alert" not in body
    assert "&lt;script&gt;alert" in body


def test_trace_page_returns_a_colored_result_and_revealed_text(
    app, service: FakeWebService
) -> None:
    client = app.test_client()
    leaked_text = f"Leaked text {MARK}{ZERO}"
    response = client.post(
        "/trace",
        data={"csrf_token": _csrf_token(client), "text": leaked_text, "reveal": "on"},
    )

    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert service.last_traced == leaked_text
    assert "outcome-traced" in body
    assert "Leaked by: Amina" in body
    assert "&lt;WJ&gt;&lt;ZWSP&gt;" in body


def test_trace_rejects_text_over_the_limit(app) -> None:
    client = app.test_client()
    response = client.post(
        "/trace",
        data={"csrf_token": _csrf_token(client), "text": "x" * 101},
    )

    assert response.status_code == 200
    assert "at most 100 characters" in response.get_data(as_text=True)
