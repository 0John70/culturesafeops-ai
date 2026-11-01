"""Stand-ins for the real agents and criteria library, so the graph runs without an LLM.

The real versions replace these once the LLM provider is decided.
"""

from typing import TypedDict

# PLACEHOLDER criterion, not community-approved. Source: WCAG 2.2, Success Criterion 3.1.3.
CRITERIA = {
    "WCAG-3.1.3": (
        "A mechanism is available for identifying specific definitions of words or "
        "phrases used in an unusual or restricted way, including idioms and jargon."
    ),
}


class Recommendation(TypedDict):
    criterion_id: str
    quoted_passage: str
    proposed_change: str


def stub_recommend(source_text: str, document_id: str) -> Recommendation:
    """Pretends to be the Recommendation agent: always cites the first sentence."""
    return {
        "criterion_id": "WCAG-3.1.3",
        "quoted_passage": source_text.split(".")[0],
        "proposed_change": "Suggestion: explain the medical term in plain language.",
    }


def stub_critic(recommendation: Recommendation, source_text: str) -> str:
    """Pretends to be the Critic agent: always returns a "supported" verdict."""
    return "supported"
