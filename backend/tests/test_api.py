import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.data.stores import get_shared_database
from tests.conftest import make_pdf

# Synthetic text written for these tests.
TEXT = "Take the analgesic as directed. Call the clinic if you feel unwell."


@pytest.fixture
def client(database):
    main.app.dependency_overrides[get_shared_database] = lambda: database
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def upload(client, data=None):
    return client.post(
        "/api/documents",
        files={"file": ("sheet.pdf", data or make_pdf(TEXT), "application/pdf")},
    )


def reviewed_finding(client):
    document_id = upload(client).json()["document_id"]
    return client.post(f"/api/documents/{document_id}/review").json()["findings"][0]


def test_upload_returns_the_document_details(client):
    response = upload(client)

    assert response.status_code == 201
    assert response.json()["filename"] == "sheet.pdf"
    assert response.json()["chunk_count"] == 1


@pytest.mark.parametrize(
    "data, status, message",
    [
        (b"not a pdf", 422, "not a PDF"),
        (make_pdf(""), 422, "no selectable text"),
        (b"%PDF-" + b"x" * (10 * 1024 * 1024), 413, "10 MB"),
    ],
)
def test_bad_uploads_are_refused_with_a_clear_message(client, data, status, message):
    response = upload(client, data)

    assert response.status_code == status
    assert message in response.json()["detail"]


def test_document_details_report_pages_without_text(client):
    document_id = upload(client, make_pdf(TEXT, "")).json()["document_id"]

    body = client.get(f"/api/documents/{document_id}").json()

    assert body["filename"] == "sheet.pdf"
    assert body["pages_without_text"] == [2]


def test_review_returns_pending_findings_with_source_and_disclaimer(client):
    document_id = upload(client).json()["document_id"]

    body = client.post(f"/api/documents/{document_id}/review").json()

    assert body["disclaimer"] == "This role is simulated; outputs are not community-approved."
    assert body["findings"][0]["status"] == "pending"
    assert body["findings"][0]["criterion_source"].startswith("WCAG 2.2")


def test_reviewing_twice_keeps_the_decision_and_adds_nothing(client):
    document_id = upload(client).json()["document_id"]
    finding = client.post(f"/api/documents/{document_id}/review").json()["findings"][0]
    client.post(f"/api/findings/{finding['id']}/decision", json={"action": "reject", "reviewer": "R"})

    findings = client.post(f"/api/documents/{document_id}/review").json()["findings"]

    assert [f["status"] for f in findings] == ["rejected"]


def test_blocked_findings_are_hidden_but_stay_in_the_audit_log(client, database):
    def bad_recommend(source_text, document_id):
        return {"criterion_id": "NOT-IN-LIBRARY", "quoted_passage": "x", "proposed_change": "y"}

    main.app.dependency_overrides[main.get_agents] = lambda: (
        lambda text, doc: [bad_recommend(text, doc)],
        lambda finding, text: "supported: ok",
    )
    document_id = upload(client).json()["document_id"]

    body = client.post(f"/api/documents/{document_id}/review").json()

    assert body["findings"] == []
    assert client.get(f"/api/documents/{document_id}/findings").json()["findings"] == []
    assert client.get("/api/audit").json()["entries"][0]["status"] == "blocked"


def test_approve_and_reject_and_edit_through_the_api(client):
    for decision, status in [
        ({"action": "approve", "reviewer": "R"}, "approved"),
        ({"action": "reject", "reviewer": "R"}, "rejected"),
        ({"action": "edit", "reviewer": "R", "proposed_change": "New words."}, "edited"),
    ]:
        finding = reviewed_finding(client)
        response = client.post(f"/api/findings/{finding['id']}/decision", json=decision)

        assert response.status_code == 200
        assert response.json()["status"] == status
        assert response.json()["reviewer"] == "R"


@pytest.mark.parametrize(
    "decision",
    [
        {"action": "publish", "reviewer": "R"},
        {"action": "approve"},
    ],
)
def test_malformed_decision_is_refused(client, decision):
    finding = reviewed_finding(client)

    assert client.post(f"/api/findings/{finding['id']}/decision", json=decision).status_code == 422


@pytest.mark.parametrize(
    "decision",
    [
        {"action": "approve", "reviewer": ""},
        {"action": "approve", "reviewer": "   "},
        {"action": "edit", "reviewer": "R"},
        {"action": "edit", "reviewer": "R", "proposed_change": "  "},
    ],
)
def test_incomplete_decision_is_refused_and_can_be_corrected(client, decision):
    finding = reviewed_finding(client)
    url = f"/api/findings/{finding['id']}/decision"

    assert client.post(url, json=decision).status_code == 422
    assert client.post(url, json={"action": "approve", "reviewer": "R"}).status_code == 200


def test_second_decision_is_refused(client):
    finding = reviewed_finding(client)
    url = f"/api/findings/{finding['id']}/decision"
    client.post(url, json={"action": "approve", "reviewer": "R"})

    response = client.post(url, json={"action": "reject", "reviewer": "Other"})

    assert response.status_code == 409


def test_unknown_ids_return_404(client):
    assert client.get("/api/documents/nope").status_code == 404
    assert client.post("/api/documents/nope/review").status_code == 404
    assert (
        client.post("/api/findings/nope/decision", json={"action": "approve", "reviewer": "R"}).status_code
        == 404
    )


def test_review_gives_a_clear_503_when_the_llm_is_unavailable(client, database):
    from app.agents.llm import LLMUnavailable

    def recommend(source_text, document_id):
        raise LLMUnavailable("Ollama is not running.")

    main.app.dependency_overrides[main.get_agents] = lambda: (recommend, lambda finding, text: "x")
    document_id = upload(client).json()["document_id"]

    response = client.post(f"/api/documents/{document_id}/review")

    assert response.status_code == 503
    assert response.json()["detail"] == "Ollama is not running."


def test_review_shows_every_problem_found_in_a_chunk(client):
    main.app.dependency_overrides[main.get_agents] = lambda: (
        lambda text, doc: [
            {"criterion_id": "WCAG-3.1.3", "quoted_passage": "analgesic", "proposed_change": "Say pain medicine."},
            {"criterion_id": "STYLE-01", "quoted_passage": "Call the clinic", "proposed_change": "Say who to call."},
        ],
        lambda finding, text: "supported: ok",
    )
    document_id = upload(client).json()["document_id"]

    findings = client.post(f"/api/documents/{document_id}/review").json()["findings"]

    assert sorted(f["criterion_id"] for f in findings) == ["STYLE-01", "WCAG-3.1.3"]


def test_progress_counts_chunks_checked(client):
    document_id = upload(client).json()["document_id"]

    before = client.get(f"/api/documents/{document_id}/progress").json()
    client.post(f"/api/documents/{document_id}/review")
    after = client.get(f"/api/documents/{document_id}/progress").json()

    assert before == {"chunk_count": 1, "chunks_checked": 0}
    assert after == {"chunk_count": 1, "chunks_checked": 1}
    assert client.get("/api/documents/nope/progress").status_code == 404


def test_audit_log_can_be_limited_to_one_document(client):
    first = upload(client).json()["document_id"]
    second = upload(client).json()["document_id"]
    client.post(f"/api/documents/{first}/review")
    client.post(f"/api/documents/{second}/review")

    entries = client.get("/api/audit", params={"document_id": first}).json()["entries"]

    assert entries and {entry["document_id"] for entry in entries} == {first}
    assert len(client.get("/api/audit").json()["entries"]) == 2 * len(entries)


def test_unexpected_error_gives_a_json_reply_the_browser_can_read():
    # No database fixture: the failure happens before one would be used.
    def broken_database():
        raise RuntimeError("simulated bug")

    main.app.dependency_overrides[get_shared_database] = broken_database
    try:
        response = TestClient(main.app).get(
            "/api/documents/any", headers={"Origin": "http://localhost:3000"}
        )
    finally:
        main.app.dependency_overrides.clear()

    assert response.status_code == 500
    assert "Something went wrong on the server" in response.json()["detail"]
    # Without this header the browser hides the reply and shows "could not be reached".
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
