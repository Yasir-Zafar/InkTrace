"""The CLI's web adapter must work when Flask calls it from request threads."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from inktrace.cli import _WebService
from inktrace.store import Store
from inktrace.trace import Outcome

KEY = bytes(range(32))
TEXT = " ".join(f"word{number}" for number in range(60))


@pytest.fixture
def service(tmp_path: Path) -> _WebService:
    db = tmp_path / "inktrace.db"
    with Store(db) as store:
        doc_id = store.create_document("Memo", TEXT)
        store.add_recipient(doc_id, "Amina")
        store.add_recipient(doc_id, "Bilal")
    return _WebService(str(db), KEY)


def _issue_and_trace(service: _WebService) -> Outcome:
    assert [document.title for document in service.list_documents()] == ["Memo"]
    assert [recipient.name for recipient in service.list_recipients(1)] == ["Amina", "Bilal"]
    copy = service.issue_copies(1, [2])[0]
    assert copy.recipient.name == "Bilal"
    return service.trace(copy.text).outcome


def test_web_service_runs_on_request_threads(service: _WebService) -> None:
    # Flask's development server handles each request on a new thread.
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [pool.submit(_issue_and_trace, service).result() for _ in range(2)]

    assert outcomes == [Outcome.TRACED, Outcome.TRACED]


def test_web_service_persists_issues_and_trace_log(service: _WebService) -> None:
    copy = service.issue_copies(1, [1])[0]
    service.trace(copy.text)

    with Store(service.db) as store:
        issued = store.connection.execute("SELECT doc_id, recipient_id FROM issued_copies")
        logged = store.connection.execute("SELECT outcome FROM trace_log")
        assert issued.fetchall() == [(1, 1)]
        assert logged.fetchall() == [("traced",)]


def test_web_service_rejects_unknown_document(service: _WebService) -> None:
    with pytest.raises(ValueError, match="document not found"):
        service.issue_copies(99, [1])
