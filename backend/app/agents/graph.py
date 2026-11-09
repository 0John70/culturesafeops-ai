"""Proof of concept for the review flow:

recommend -> critic -> citation failed? -> blocked (hidden from the reviewer)
                    -> citation passed? -> pause for the reviewer -> resume with the decision
"""

import logging
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agents.agents import make_agents
from app.agents.citation import CitationResult, check_citation
from app.agents.llm import FakeProvider
from app.data.criteria import criterion_ids

logger = logging.getLogger(__name__)


class FindingState(TypedDict, total=False):
    finding_id: str
    # One problem the Recommendation agent already found. When given, the agent is not called.
    recommendation: dict
    document_id: str
    source_text: str  # never changed by the graph, even when a reviewer edits a finding
    criterion_id: str
    quoted_passage: str
    proposed_change: str
    critic_verdict: str
    # no_issue stays in LangGraph's state only. It is never saved as a finding.
    status: Literal["no_issue", "blocked", "pending", "approved", "edited", "rejected"]
    reviewer: str
    block_reason: str
    timestamp: str


def _check_citation(state: FindingState) -> CitationResult:
    # .get: an LLM reply with a field missing should be blocked, not crash the run.
    return check_citation(
        state.get("criterion_id"),
        state.get("quoted_passage"),
        state["source_text"],
        KNOWN_CRITERION_IDS,
    )


KNOWN_CRITERION_IDS = criterion_ids()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def block(state: FindingState) -> FindingState:
    # An agent failure sets its own reason; otherwise the citation check gives it.
    reason = state.get("block_reason") or _check_citation(state).reason
    logger.warning(
        "Blocked finding: document=%s criterion=%s reason=%s",
        state["document_id"],
        state.get("criterion_id"),
        reason,
    )
    return {"status": "blocked", "block_reason": reason, "timestamp": _now()}


def _decision_error(decision) -> str | None:
    if not isinstance(decision, dict) or not decision.get("reviewer"):
        return "A decision must name the reviewer"
    action = decision.get("action")
    if action not in ("approve", "edit", "reject"):
        return f"Unknown reviewer action: {action}"
    if action == "edit" and not decision.get("proposed_change"):
        return "An edit must include the new proposed change"
    return None


def review(state: FindingState) -> FindingState:
    # LangGraph re-runs this whole node on resume, so nothing before interrupt()
    # should have side effects. The first run pauses here; the resume returns the decision.
    request = {
        "criterion_id": state["criterion_id"],
        "quoted_passage": state["quoted_passage"],
        "proposed_change": state["proposed_change"],
        "critic_verdict": state["critic_verdict"],
    }
    decision = interrupt(request)

    # Ask again rather than raise: LangGraph saves resume values, so raising here
    # would replay the same bad decision on every retry and the finding would be stuck.
    while error := _decision_error(decision):
        decision = interrupt({**request, "error": error})

    update: FindingState = {"reviewer": decision["reviewer"], "timestamp": _now()}
    if decision["action"] == "approve":
        update["status"] = "approved"
    elif decision["action"] == "reject":
        update["status"] = "rejected"
    else:
        update["status"] = "edited"
        update["proposed_change"] = decision["proposed_change"]
    return update


def build_graph(
    checkpointer,
    recommend: Callable | None = None,
    critic: Callable | None = None,
    store_finding: Callable[[FindingState], None] = lambda state: None,
):
    """The agents are parameters so tests can force a bad citation, and real agents can be swapped in.

    Without them, the fake LLM is used, so nothing here needs a real model.
    """
    fake_recommend, fake_critic = make_agents(FakeProvider())
    # A run here handles one finding, so recommend() returns one problem or None.
    recommend = recommend or (lambda text, document_id: next(iter(fake_recommend(text, document_id)), None))
    critic = critic or fake_critic

    def recommend_node(state: FindingState) -> FindingState:
        if "recommendation" in state:
            recommendation = state["recommendation"]
        else:
            recommendation = recommend(state["source_text"], state["document_id"])
        if recommendation is None:
            # Nothing to flag in this chunk, so no finding is created.
            return {"status": "no_issue"}
        return {**recommendation, "status": "pending"}

    def route_after_recommend(state: FindingState) -> str:
        if state["status"] == "no_issue":
            return END
        return "block" if state.get("block_reason") else "critic"

    def critic_node(state: FindingState) -> FindingState:
        return {"critic_verdict": critic(state, state["source_text"])}

    def route_after_critic(state: FindingState) -> str:
        return "record_pending" if _check_citation(state).valid else "block"

    # Saving is its own step, not part of review(), because review() re-runs on resume.
    def record_node(state: FindingState) -> FindingState:
        store_finding(state)
        return {}

    graph = StateGraph(FindingState)
    graph.add_node("recommend", recommend_node)
    graph.add_node("critic", critic_node)
    graph.add_node("review", review)
    graph.add_node("block", block)
    graph.add_node("record_pending", record_node)
    graph.add_node("record_outcome", record_node)

    graph.add_edge(START, "recommend")
    graph.add_conditional_edges("recommend", route_after_recommend, [END, "block", "critic"])
    graph.add_conditional_edges(
        "critic", route_after_critic, ["record_pending", "block"]
    )
    graph.add_edge("record_pending", "review")
    graph.add_edge("review", "record_outcome")
    graph.add_edge("block", "record_outcome")
    graph.add_edge("record_outcome", END)

    # The checkpointer saves state at each step, which is what makes pausing possible.
    return graph.compile(checkpointer=checkpointer)
