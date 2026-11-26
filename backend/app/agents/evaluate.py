"""Runs the agents over PDFs and measures them, for comparing LLM providers in A2.

Run with, for example:
    LLM_PROVIDER=ollama python -m app.agents.evaluate eval/*.pdf --answer-key eval/answer_key.json

Add --pipeline baseline to measure the single-prompt RAG baseline instead
(see baseline.py). It has no Critic, so its findings show "no critic".

Nothing is saved to the database and no reviewer is involved. It reports what the
agents proposed, what the citation check blocked, how long it took and, with an
answer key, how many of the seeded problems were found.
"""

import argparse
import json
import time
from pathlib import Path

from app.agents.agents import make_agents
from app.agents.citation import check_citation
from app.agents.llm import get_provider
from app.data.criteria import criterion_ids
from app.data.documents import chunk_pages, extract_pages


def evaluate_file(path: Path, recommend, critic, known_ids: set[str]) -> list[dict]:
    rows = []
    for chunk in chunk_pages(extract_pages(path.read_bytes())):
        problems = recommend(chunk.text, path.name)
        if not problems:
            rows.append({"file": path.name, "chunk": chunk.index, "outcome": "no_issue"})
        for problem in problems:
            row = {"file": path.name, "chunk": chunk.index}
            if "block_reason" in problem:
                row["outcome"] = f"blocked: {problem['block_reason']}"
            else:
                row.update(problem)
                citation = check_citation(
                    problem.get("criterion_id"), problem.get("quoted_passage"), chunk.text, known_ids
                )
                if citation.valid:
                    row["outcome"] = "finding"
                    # The baseline has no Critic, so there is no verdict to record.
                    row["critic_verdict"] = critic(problem, chunk.text) if critic else "no critic"
                else:
                    row["outcome"] = f"blocked: {citation.reason}"
            rows.append(row)
    return rows


def matches(expected: dict, row: dict) -> bool:
    """A seeded problem counts as found if a valid finding cites the expected criterion
    and its quote overlaps the expected text."""
    quote = row.get("quoted_passage") or ""
    text = expected["text"]
    return (
        row["outcome"] == "finding"
        and row["file"] == expected["file"]
        and row.get("criterion_id") in expected["criterion_ids"]
        and bool(quote)
        and (quote in text or text in quote)
    )


def summarise(rows: list[dict], calls, seconds: float, answer_key: list[dict] | None) -> dict:
    outcomes: dict[str, int] = {}
    for row in rows:
        outcomes[row["outcome"]] = outcomes.get(row["outcome"], 0) + 1
    findings = [row for row in rows if row["outcome"] == "finding"]
    summary = {
        "chunks": len({(row["file"], row["chunk"]) for row in rows}),
        "rows": len(rows),
        "outcomes": outcomes,
        "critic_supported": sum(1 for row in findings if row["critic_verdict"].startswith("supported")),
        "findings": len(findings),
        "llm_calls": len(calls),
        "llm_call_failures": sum(1 for call in calls if call.outcome != "ok"),
        "input_tokens": sum(call.input_tokens or 0 for call in calls),
        "output_tokens": sum(call.output_tokens or 0 for call in calls),
        "total_seconds": round(seconds, 1),
        "seconds_per_chunk": round(seconds / len({(r["file"], r["chunk"]) for r in rows}), 1) if rows else None,
    }
    if answer_key is not None:
        found = [expected for expected in answer_key if any(matches(expected, row) for row in rows)]
        summary["seeded_problems"] = len(answer_key)
        summary["seeded_problems_found"] = len(found)
        summary["findings_not_in_answer_key"] = sum(
            1 for row in findings if not any(matches(expected, row) for expected in answer_key)
        )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdfs", nargs="+", type=Path)
    parser.add_argument("--answer-key", type=Path, help="JSON list of seeded problems")
    parser.add_argument("--out", type=Path, help="Write every row and the summary as JSON")
    parser.add_argument(
        "--pipeline",
        choices=["agents", "baseline"],
        default="agents",
        help="agents: Recommendation + Critic (the app). baseline: single-prompt RAG, no Critic.",
    )
    args = parser.parse_args()

    provider = get_provider()
    if args.pipeline == "baseline":
        # Imported here so the agents run does not need Chroma.
        from app.agents.baseline import make_baseline
        from app.data.stores import get_criteria_collection

        recommend, critic = make_baseline(provider, get_criteria_collection()), None
    else:
        recommend, critic = make_agents(provider)
    answer_key = json.loads(args.answer_key.read_text()) if args.answer_key else None

    started = time.monotonic()
    rows = []
    for path in args.pdfs:
        rows += evaluate_file(path, recommend, critic, criterion_ids())
    summary = {
        "pipeline": args.pipeline,
        "provider": provider.name,
        "model": provider.model,
        **summarise(rows, provider.calls, time.monotonic() - started, answer_key),
    }

    print(json.dumps(summary, indent=2))
    if args.out:
        args.out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2) + "\n")


if __name__ == "__main__":
    main()
