import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.agents.graph import build_graph

# Synthetic text written for this test.
SOURCE = "Take the analgesic as directed. Call the clinic if you feel unwell."
START_STATE = {"document_id": "doc-1", "source_text": SOURCE}
CONFIG = {"configurable": {"thread_id": "finding-1"}}


def pause_for_review(saver=None):
    graph = build_graph(saver or InMemorySaver())
    result = graph.invoke(START_STATE, CONFIG)
    return graph, result


def bad_recommend(criterion_id, quoted_passage):
    def recommend(source_text, document_id):
        return {
            "criterion_id": criterion_id,
            "quoted_passage": quoted_passage,
            "proposed_change": "Suggestion: anything.",
        }

    return recommend


def test_valid_finding_pauses_for_reviewer():
    graph, result = pause_for_review()

    assert result["status"] == "pending"
    assert result["__interrupt__"][0].value["criterion_id"] == "WCAG-3.1.3"
    assert graph.get_state(CONFIG).next == ("review",)


def test_approve():
    graph, _ = pause_for_review()
    result = graph.invoke(
        Command(resume={"action": "approve", "reviewer": "Test Reviewer"}), CONFIG
    )

    assert result["status"] == "approved"
    assert result["reviewer"] == "Test Reviewer"
    assert result["timestamp"]
    assert graph.get_state(CONFIG).next == ()


def test_reject():
    graph, _ = pause_for_review()
    result = graph.invoke(
        Command(resume={"action": "reject", "reviewer": "Test Reviewer"}), CONFIG
    )

    assert result["status"] == "rejected"


def test_edit_changes_the_finding_but_not_the_source_document():
    graph, _ = pause_for_review()
    result = graph.invoke(
        Command(
            resume={
                "action": "edit",
                "reviewer": "Test Reviewer",
                "proposed_change": "Say 'pain medicine'.",
            }
        ),
        CONFIG,
    )

    assert result["status"] == "edited"
    assert result["proposed_change"] == "Say 'pain medicine'."
    assert result["source_text"] == SOURCE


def test_resume_works_from_a_new_graph_using_the_saved_state():
    saver = InMemorySaver()
    pause_for_review(saver)

    new_graph = build_graph(saver)
    result = new_graph.invoke(
        Command(resume={"action": "approve", "reviewer": "Test Reviewer"}), CONFIG
    )

    assert result["status"] == "approved"
    assert result["source_text"] == SOURCE


@pytest.mark.parametrize(
    "criterion_id, quoted_passage",
    [
        ("NOT-IN-LIBRARY", "Take the analgesic as directed"),  # missing criterion
        ("WCAG-3.1.3", "Take the analgesic twice daily"),  # altered quote
        ("WCAG-3.1.3", ""),  # empty quote would match any text
    ],
)
def test_failed_citation_is_blocked_and_never_reaches_the_reviewer(
    criterion_id, quoted_passage
):
    graph = build_graph(
        InMemorySaver(), recommend=bad_recommend(criterion_id, quoted_passage)
    )
    result = graph.invoke(START_STATE, CONFIG)

    assert result["status"] == "blocked"
    assert result["timestamp"]
    assert "__interrupt__" not in result
    assert graph.get_state(CONFIG).next == ()


def test_reply_with_missing_fields_is_blocked_not_a_crash():
    graph = build_graph(
        InMemorySaver(),
        recommend=lambda source_text, document_id: {"proposed_change": "Anything."},
    )

    result = graph.invoke(START_STATE, CONFIG)

    assert result["status"] == "blocked"


def test_chunk_with_no_issue_creates_no_finding():
    graph = build_graph(InMemorySaver(), recommend=lambda source_text, document_id: None)

    result = graph.invoke(START_STATE, CONFIG)

    assert result["status"] == "no_issue"
    assert "__interrupt__" not in result
    assert graph.get_state(CONFIG).next == ()


def test_agent_failure_is_blocked_with_its_own_reason():
    graph = build_graph(
        InMemorySaver(), recommend=lambda source_text, document_id: {"block_reason": "invalid_reply"}
    )

    result = graph.invoke(START_STATE, CONFIG)

    assert result["status"] == "blocked"
    assert result["block_reason"] == "invalid_reply"


def test_blocked_finding_logs_the_reason(caplog):
    graph = build_graph(
        InMemorySaver(),
        recommend=bad_recommend("NOT-IN-LIBRARY", "Take the analgesic as directed"),
    )

    graph.invoke(START_STATE, CONFIG)

    assert "reason=criterion_not_in_library" in caplog.text
    assert "document=doc-1" in caplog.text


@pytest.mark.parametrize(
    "decision",
    [
        {"action": "publish", "reviewer": "Test Reviewer"},
        {"action": "approve", "reviewer": ""},
        {"action": "edit", "reviewer": "Test Reviewer"},
        "approve",
    ],
)
def test_invalid_decision_asks_again_and_a_valid_one_still_works(decision):
    graph, _ = pause_for_review()

    result = graph.invoke(Command(resume=decision), CONFIG)

    assert result["status"] == "pending"
    assert result["__interrupt__"][0].value["error"]
    assert graph.get_state(CONFIG).next == ("review",)

    result = graph.invoke(
        Command(resume={"action": "approve", "reviewer": "Test Reviewer"}), CONFIG
    )
    assert result["status"] == "approved"
