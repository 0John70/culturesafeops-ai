"""The placeholder criteria library. criteria.json is the single source of truth.

Every passage is quoted from a published source and labelled PLACEHOLDER. It is not
community-approved. Only add criteria from a published source, then run verify_criteria.
"""

import json
from pathlib import Path

from pydantic import BaseModel

from app.data.stores import get_criteria_collection

CRITERIA_FILE = Path(__file__).with_name("criteria.json")


class Criterion(BaseModel):
    id: str
    title: str
    status: str
    source: str
    source_url: str
    passage: str


def load_library() -> list[Criterion]:
    return [Criterion(**row) for row in json.loads(CRITERIA_FILE.read_text())]


def criterion_ids() -> set[str]:
    return {criterion.id for criterion in load_library()}


def load_into_chroma(collection, criteria: list[Criterion]) -> None:
    """Makes the collection match the library. Safe to run repeatedly."""
    current_ids = {criterion.id for criterion in criteria}
    # upsert alone would leave behind any criterion removed from the file.
    removed_ids = [i for i in collection.get(include=[])["ids"] if i not in current_ids]
    if removed_ids:
        collection.delete(ids=removed_ids)

    collection.upsert(
        ids=[criterion.id for criterion in criteria],
        documents=[criterion.passage for criterion in criteria],
        metadatas=[
            {
                "title": criterion.title,
                "status": criterion.status,
                "source": criterion.source,
                "source_url": criterion.source_url,
            }
            for criterion in criteria
        ],
    )


def search_criteria(collection, text: str, count: int = 3) -> list[str]:
    """Returns the ids of the criteria closest in meaning to the text, best first."""
    return collection.query(query_texts=[text], n_results=count)["ids"][0]


if __name__ == "__main__":
    # Run with: python -m app.data.criteria
    library = load_library()
    collection = get_criteria_collection()
    load_into_chroma(collection, library)
    print(f"Chroma now holds {collection.count()} criteria")
