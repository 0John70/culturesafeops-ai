from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from pymongo.errors import PyMongoError

from app.agents.review_flow import build_saved_graph, start_finding, submit_decision
from app.data.audit import add_audit_entry, list_audit_entries
from app.data.findings import Finding
from app.data.stores import get_shared_database
from app.main import app

# Synthetic text written for this test.
SOURCE = "Take the analgesic as directed. Call the clinic if you feel unwell."


def bad_recommend(source_text, document_id):
    return {
        "criterion_id": "NOT-IN-LIBRARY",
        "quoted_passage": "Take the analgesic as directed",
        "proposed_change": "Suggestion: anything.",
    }


def statuses(database):
    return [entry["status"] for entry in list_audit_entries(database)]


def test_decision_keeps_both_the_proposal_and_the_decision(database):
    graph = build_saved_graph(database)
    start_finding(graph, "f1", "doc-1", SOURCE)
    submit_decision(graph, "f1", {"action": "approve", "reviewer": "Test Reviewer"})

    pending, approved = list_audit_entries(database)
    assert pending["status"] == "pending"
    assert pending["reviewer"] is None
    assert approved["status"] == "approved"
    assert approved["reviewer"] == "Test Reviewer"
    assert approved["timestamp"] >= pending["timestamp"]


def test_edit_keeps_the_original_wording_in_the_trail(database):
    graph = build_saved_graph(database)
    start_finding(graph, "f1", "doc-1", SOURCE)
    original = list_audit_entries(database)[0]["proposed_change"]
    submit_decision(
        graph,
        "f1",
        {"action": "edit", "reviewer": "Test Reviewer", "proposed_change": "Say 'pain medicine'."},
    )

    pending, edited = list_audit_entries(database)
    assert pending["proposed_change"] == original
    assert edited["proposed_change"] == "Say 'pain medicine'."


def test_blocked_finding_is_in_the_trail_with_its_reason(database):
    start_finding(build_saved_graph(database, recommend=bad_recommend), "f1", "doc-1", SOURCE)

    entries = list_audit_entries(database)
    assert [entry["status"] for entry in entries] == ["blocked"]
    assert entries[0]["block_reason"] == "criterion_not_in_library"
    assert entries[0]["criterion_source"] is None


def test_entry_names_the_published_source_of_the_criterion(database):
    start_finding(build_saved_graph(database), "f1", "doc-1", SOURCE)

    assert list_audit_entries(database)[0]["criterion_source"].startswith("WCAG 2.2")


def test_invalid_decision_adds_no_entry(database):
    graph = build_saved_graph(database)
    start_finding(graph, "f1", "doc-1", SOURCE)
    submit_decision(graph, "f1", {"action": "publish", "reviewer": "Test Reviewer"})

    assert statuses(database) == ["pending"]


def test_re_running_a_step_keeps_the_original_entry(database):
    first = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
    later = datetime(2026, 11, 1, 13, 0, tzinfo=timezone.utc)
    add_audit_entry(database, Finding(id="f1", document_id="d", status="pending", timestamp=first))
    add_audit_entry(database, Finding(id="f1", document_id="d", status="pending", timestamp=later))

    entries = list_audit_entries(database)
    assert len(entries) == 1
    assert entries[0]["timestamp"] == first


def test_failed_finding_write_is_recovered_on_retry(database, monkeypatch):
    import app.agents.review_flow as review_flow

    graph = build_saved_graph(database)

    def fail(*args):
        raise PyMongoError("simulated failure")

    monkeypatch.setattr(review_flow, "save_finding", fail)
    try:
        start_finding(graph, "f1", "doc-1", SOURCE)
    except PyMongoError:
        pass
    assert statuses(database) == ["pending"]

    monkeypatch.undo()
    graph.invoke(None, {"configurable": {"thread_id": "f1"}})

    assert database["findings"].find_one({"_id": "f1"})["status"] == "pending"
    assert statuses(database) == ["pending"]


def client_for(database):
    app.dependency_overrides[get_shared_database] = lambda: database
    return TestClient(app)


def test_audit_endpoint_returns_entries_and_the_disclaimer(database):
    start_finding(build_saved_graph(database), "f1", "doc-1", SOURCE)

    try:
        response = client_for(database).get("/api/audit")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["disclaimer"] == "This role is simulated; outputs are not community-approved."
    assert body["entries"][0]["finding_id"] == "f1"


def test_audit_endpoint_gives_a_clear_error_if_the_database_is_down():
    broken = MagicMock()
    broken.__getitem__.return_value.find.side_effect = PyMongoError("down")

    try:
        response = client_for(broken).get("/api/audit")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json()["detail"] == "The database is not available"


def test_audit_endpoint_gives_a_clear_error_if_the_first_connection_fails():
    def fail():
        raise PyMongoError("down")

    app.dependency_overrides[get_shared_database] = fail
    try:
        response = TestClient(app).get("/api/audit")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
