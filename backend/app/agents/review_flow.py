"""Starts a finding and applies reviewer decisions, with everything saved in MongoDB.

Each finding runs as its own LangGraph thread, using the finding id as the thread id.
Paused reviews live in MongoDB, so they survive a backend restart.
"""

from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.types import Command
from pymongo.database import Database

from app.agents.agents import make_agents
from app.agents.graph import FindingState, build_graph
from app.agents.llm import get_provider
from app.data.audit import add_audit_entry
from app.data.findings import Finding, save_finding


class ReviewFlowError(Exception):
    """The finding is not in a state where this action is allowed."""


class FindingNotFound(ReviewFlowError):
    pass


def _text_or_none(value: object) -> str | None:
    # Agent replies can hold the wrong type. A blocked finding must still be recorded.
    return value if isinstance(value, str) else None


def _to_finding(state: FindingState) -> Finding:
    return Finding(
        id=state["finding_id"],
        document_id=state["document_id"],
        criterion_id=_text_or_none(state.get("criterion_id")),
        quoted_passage=_text_or_none(state.get("quoted_passage")),
        proposed_change=_text_or_none(state.get("proposed_change")),
        critic_verdict=_text_or_none(state.get("critic_verdict")),
        status=state["status"],
        reviewer=state.get("reviewer"),
        block_reason=state.get("block_reason"),
        **({"timestamp": state["timestamp"]} if state.get("timestamp") else {}),
    )


def build_saved_graph(database: Database, **agents):
    """Uses the LLM named in LLM_PROVIDER unless agents are passed in."""
    if not agents:
        recommend, critic = make_agents(get_provider())
        agents = {"recommend": recommend, "critic": critic}

    def store_finding(state: FindingState) -> None:
        finding = _to_finding(state)
        # Audit first: if the second write fails, the step re-runs and nothing is lost.
        add_audit_entry(database, finding)
        save_finding(database, finding)

    return build_graph(
        MongoDBSaver(database.client, db_name=database.name),
        store_finding=store_finding,
        **agents,
    )


def _config(finding_id: str) -> dict:
    return {"configurable": {"thread_id": finding_id}}


def start_finding(graph, finding_id: str, document_id: str, source_text: str) -> dict:
    config = _config(finding_id)
    # Starting again would restart the run and could overwrite a reviewer's decision.
    if graph.get_state(config).values:
        raise ReviewFlowError(f"Finding {finding_id} already exists")
    return graph.invoke(
        {
            "finding_id": finding_id,
            "document_id": document_id,
            "source_text": source_text,
        },
        config,
    )


def review_document(graph, document: dict) -> None:
    """Runs every chunk. Safe to repeat: finished chunks are skipped, and a chunk
    that stopped part-way (for example, the LLM went offline) carries on."""
    for chunk in document["chunks"]:
        finding_id = f"{document['_id']}-{chunk['index']}"
        state = graph.get_state(_config(finding_id))
        if not state.values:
            start_finding(graph, finding_id, document["_id"], chunk["text"])
        elif state.next and state.next != ("review",):
            graph.invoke(None, _config(finding_id))


def submit_decision(graph, finding_id: str, decision: dict) -> dict:
    """If the decision is invalid, the result's interrupt holds the error and it stays pending."""
    config = _config(finding_id)
    if not graph.get_state(config).values:
        raise FindingNotFound(f"Finding {finding_id} does not exist")
    if graph.get_state(config).next != ("review",):
        raise ReviewFlowError(f"Finding {finding_id} is not waiting for a decision")
    return graph.invoke(Command(resume=decision), config)
