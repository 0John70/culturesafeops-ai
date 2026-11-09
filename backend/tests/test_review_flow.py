import subprocess
import sys

import pytest

from app.agents.review_flow import (
    ReviewFlowError,
    build_saved_graph,
    review_document,
    start_finding,
    submit_decision,
)
from app.data.findings import get_finding

# Synthetic text written for this test.
SOURCE = "Take the analgesic as directed. Call the clinic if you feel unwell."
APPROVE = {"action": "approve", "reviewer": "Test Reviewer"}


def bad_recommend(source_text, document_id):
    return {
        "criterion_id": "NOT-IN-LIBRARY",
        "quoted_passage": "Take the analgesic as directed",
        "proposed_change": "Suggestion: anything.",
    }


def test_valid_finding_is_saved_as_pending(database):
    graph = build_saved_graph(database)
    start_finding(graph, "f1", "doc-1", SOURCE)

    saved = get_finding(database, "f1")
    assert saved.status == "pending"
    assert saved.document_id == "doc-1"
    assert saved.criterion_id == "WCAG-3.1.3"
    assert saved.reviewer is None


def test_decision_updates_the_saved_finding(database):
    graph = build_saved_graph(database)
    start_finding(graph, "f1", "doc-1", SOURCE)
    submit_decision(graph, "f1", APPROVE)

    saved = get_finding(database, "f1")
    assert saved.status == "approved"
    assert saved.reviewer == "Test Reviewer"


def test_edit_saves_the_new_wording(database):
    graph = build_saved_graph(database)
    start_finding(graph, "f1", "doc-1", SOURCE)
    submit_decision(
        graph,
        "f1",
        {"action": "edit", "reviewer": "Test Reviewer", "proposed_change": "Say 'pain medicine'."},
    )

    saved = get_finding(database, "f1")
    assert saved.status == "edited"
    assert saved.proposed_change == "Say 'pain medicine'."


def test_blocked_finding_is_saved_with_its_reason(database):
    graph = build_saved_graph(database, recommend=bad_recommend)
    result = start_finding(graph, "f1", "doc-1", SOURCE)

    assert "__interrupt__" not in result
    saved = get_finding(database, "f1")
    assert saved.status == "blocked"
    assert saved.block_reason == "criterion_not_in_library"


def test_blocked_finding_with_missing_fields_is_still_saved(database):
    graph = build_saved_graph(
        database, recommend=lambda source_text, document_id: {"criterion_id": 3}
    )
    start_finding(graph, "f1", "doc-1", SOURCE)

    saved = get_finding(database, "f1")
    assert saved.status == "blocked"
    assert saved.criterion_id is None


def test_invalid_decision_leaves_the_finding_pending(database):
    graph = build_saved_graph(database)
    start_finding(graph, "f1", "doc-1", SOURCE)

    result = submit_decision(graph, "f1", {"action": "publish", "reviewer": "Test Reviewer"})

    assert result["__interrupt__"][0].value["error"]
    assert get_finding(database, "f1").status == "pending"
    submit_decision(graph, "f1", APPROVE)
    assert get_finding(database, "f1").status == "approved"


def test_second_decision_cannot_overwrite_the_first(database):
    graph = build_saved_graph(database)
    start_finding(graph, "f1", "doc-1", SOURCE)
    submit_decision(graph, "f1", APPROVE)

    with pytest.raises(ReviewFlowError):
        submit_decision(graph, "f1", {"action": "reject", "reviewer": "Someone Else"})
    assert get_finding(database, "f1").status == "approved"


def test_starting_the_same_finding_twice_is_refused(database):
    graph = build_saved_graph(database)
    start_finding(graph, "f1", "doc-1", SOURCE)
    submit_decision(graph, "f1", APPROVE)

    with pytest.raises(ReviewFlowError):
        start_finding(graph, "f1", "doc-1", SOURCE)
    assert get_finding(database, "f1").status == "approved"


def test_decision_on_a_blocked_or_unknown_finding_is_refused(database):
    graph = build_saved_graph(database, recommend=bad_recommend)
    start_finding(graph, "f1", "doc-1", SOURCE)

    with pytest.raises(ReviewFlowError):
        submit_decision(graph, "f1", APPROVE)
    with pytest.raises(ReviewFlowError):
        submit_decision(graph, "no-such-finding", APPROVE)
    assert get_finding(database, "f1").status == "blocked"


def test_paused_review_survives_a_backend_restart(database):
    # A separate Python process pauses the review and exits, like a backend shutting down.
    script = f"""
from app.agents.review_flow import build_saved_graph, start_finding
from app.data.stores import get_database
graph = build_saved_graph(get_database({database.name!r}))
start_finding(graph, "f1", "doc-1", {SOURCE!r})
"""
    subprocess.run([sys.executable, "-c", script], check=True)
    assert get_finding(database, "f1").status == "pending"

    submit_decision(build_saved_graph(database), "f1", APPROVE)

    assert get_finding(database, "f1").status == "approved"


def two_chunk_document():
    return {
        "_id": "doc-1",
        "chunks": [
            {"index": 0, "text": SOURCE},
            {"index": 1, "text": "Click here for more details."},
        ],
    }


def problem(criterion_id, quote):
    return {"criterion_id": criterion_id, "quoted_passage": quote, "proposed_change": "Suggestion."}


def test_each_problem_in_a_chunk_becomes_its_own_finding(database):
    def recommend(source_text, document_id):
        if source_text == SOURCE:
            return [problem("WCAG-3.1.3", "analgesic"), problem("STYLE-01", "Call the clinic")]
        return [problem("WCAG-2.4.4", "Click here")]

    review_document(build_saved_graph(database), two_chunk_document(), database, recommend)

    assert get_finding(database, "doc-1-0-0").criterion_id == "WCAG-3.1.3"
    assert get_finding(database, "doc-1-0-1").criterion_id == "STYLE-01"
    assert get_finding(database, "doc-1-1-0").quoted_passage == "Click here"
    assert database["findings"].count_documents({"status": "pending"}) == 3


def test_one_bad_problem_is_blocked_without_affecting_the_others(database):
    def recommend(source_text, document_id):
        return [problem("WCAG-3.1.3", "analgesic"), problem("WCAG-3.1.3", "not in the text")]

    document = {"_id": "doc-1", "chunks": [{"index": 0, "text": SOURCE}]}
    review_document(build_saved_graph(database), document, database, recommend)

    assert get_finding(database, "doc-1-0-0").status == "pending"
    assert get_finding(database, "doc-1-0-1").status == "blocked"
    assert get_finding(database, "doc-1-0-1").block_reason == "quote_not_in_source"


def test_agent_failure_on_a_chunk_is_recorded_as_one_blocked_finding(database):
    document = {"_id": "doc-1", "chunks": [{"index": 0, "text": SOURCE}]}
    review_document(
        build_saved_graph(database), document, database, lambda text, doc: [{"block_reason": "invalid_reply"}]
    )

    assert get_finding(database, "doc-1-0-0").block_reason == "invalid_reply"


def test_reviewing_again_reuses_the_saved_problems_and_keeps_decisions(database):
    calls = []

    def recommend(source_text, document_id):
        calls.append(source_text)
        # A real LLM may answer differently each time; the saved answer must win.
        return [problem("WCAG-3.1.3", "analgesic")] if len(calls) <= 2 else [problem("STYLE-01", "Call the clinic")]

    graph = build_saved_graph(database)
    review_document(graph, two_chunk_document(), database, recommend)
    submit_decision(graph, "doc-1-0-0", APPROVE)
    review_document(graph, two_chunk_document(), database, recommend)

    assert len(calls) == 2
    assert get_finding(database, "doc-1-0-0").status == "approved"
    assert database["findings"].count_documents({}) == 2


def test_no_issue_chunk_saves_no_finding_and_is_not_asked_again(database):
    calls = []

    def recommend(source_text, document_id):
        calls.append(1)
        return []

    graph = build_saved_graph(database)
    document = {"_id": "doc-1", "chunks": [{"index": 0, "text": SOURCE}]}
    review_document(graph, document, database, recommend)
    review_document(graph, document, database, recommend)

    assert database["findings"].count_documents({}) == 0
    assert len(calls) == 1


def test_review_carries_on_after_the_llm_was_unavailable(database):
    from app.agents.llm import LLMUnavailable

    state = {"down": True}

    def critic(finding, source_text):
        if state["down"]:
            raise LLMUnavailable("down")
        return "supported: ok"

    graph = build_saved_graph(database, critic=critic)
    document = {"_id": "doc-1", "chunks": [{"index": 0, "text": SOURCE}]}
    recommend = lambda text, doc: [problem("WCAG-3.1.3", "analgesic")]
    with pytest.raises(LLMUnavailable):
        review_document(graph, document, database, recommend)
    assert get_finding(database, "doc-1-0-0") is None

    state["down"] = False
    review_document(graph, document, database, recommend)

    saved = get_finding(database, "doc-1-0-0")
    assert saved.status == "pending"
    assert saved.critic_verdict == "supported: ok"


def test_recommendation_unavailable_saves_nothing_and_asks_again_next_time(database):
    from app.agents.llm import LLMUnavailable

    state = {"down": True}

    def recommend(source_text, document_id):
        if state["down"]:
            raise LLMUnavailable("down")
        return [problem("WCAG-3.1.3", "analgesic")]

    document = {"_id": "doc-1", "chunks": [{"index": 0, "text": SOURCE}]}
    with pytest.raises(LLMUnavailable):
        review_document(build_saved_graph(database), document, database, recommend)
    assert database["chunk_reviews"].count_documents({}) == 0

    state["down"] = False
    review_document(build_saved_graph(database), document, database, recommend)
    assert get_finding(database, "doc-1-0-0").status == "pending"
