"""The citation check. Plain code, not an LLM, so the rule cannot be argued with.

A finding is valid only if its criterion is in the library and its quote is in the source.
"""

import re
from collections.abc import Collection

from pydantic import BaseModel


class CitationResult(BaseModel):
    valid: bool
    reason: str | None = None  # why it failed, kept for the log


def _collapse_whitespace(text: str) -> str:
    # PDF extraction breaks lines mid-sentence, which must not count as an altered quote.
    return re.sub(r"\s+", " ", text).strip()


def _quote_appears_in(quote: str, source: str) -> bool:
    # Whole words only: "pain" must not match inside "painting". Otherwise exact,
    # including capitals and punctuation, because any other change alters the quote.
    pattern = r"(?<!\w)" + re.escape(quote) + r"(?!\w)"
    return re.search(pattern, source) is not None


def check_citation(
    criterion_id: object,
    quoted_passage: object,
    source_text: str,
    known_criterion_ids: Collection[str],
) -> CitationResult:
    # The ids and quotes come from an LLM, so they may be the wrong type.
    if not isinstance(criterion_id, str) or criterion_id not in known_criterion_ids:
        return CitationResult(valid=False, reason="criterion_not_in_library")

    if not isinstance(quoted_passage, str):
        return CitationResult(valid=False, reason="empty_quote")
    quote = _collapse_whitespace(quoted_passage)
    if not quote:
        return CitationResult(valid=False, reason="empty_quote")

    if not _quote_appears_in(quote, _collapse_whitespace(source_text)):
        return CitationResult(valid=False, reason="quote_not_in_source")

    return CitationResult(valid=True)
