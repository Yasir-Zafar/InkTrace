from inktrace.store import Store


def test_store_creates_and_looks_up_recipients() -> None:
    with Store(":memory:") as store:
        document_id = store.create_document("Demo", "plain text")
        recipient_id = store.add_recipient(document_id, "Amina", "amina@example.test")

        assert store.documents() == [(document_id, "Demo")]
        assert store.recipients(document_id) == [(recipient_id, "Amina", "amina@example.test")]
        assert store.lookup_recipient(document_id, recipient_id) == "Amina"
        assert store.lookup_recipient(document_id, 99) is None
        assert store.document_text(document_id) == "plain text"
        assert store.document_text(99) is None


def test_store_records_issue_and_trace_log() -> None:
    with Store(":memory:") as store:
        document_id = store.create_document("Demo", "plain text")
        recipient_id = store.add_recipient(document_id, "Amina")
        store.record_issue(document_id, recipient_id, "watermarked text")
        store.log_trace("traced", {"recipient": "Amina"})

        issue = store.connection.execute("SELECT sha256_of_copy FROM issued_copies").fetchone()
        trace = store.connection.execute("SELECT outcome, details_json FROM trace_log").fetchone()
        assert issue is not None
        assert trace == ("traced", '{"recipient": "Amina"}')
