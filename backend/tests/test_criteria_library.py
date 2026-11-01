import pytest

from app.data.criteria import load_into_chroma, load_library, search_criteria
from app.data.stores import get_chroma_client, get_criteria_collection

TEST_COLLECTION = "criteria_library_test"


def test_library_has_15_to_25_criteria_with_unique_ids():
    library = load_library()
    ids = [criterion.id for criterion in library]

    assert 15 <= len(library) <= 25
    assert len(ids) == len(set(ids))


def test_every_criterion_is_labelled_placeholder_and_has_a_source():
    for criterion in load_library():
        assert criterion.status == "PLACEHOLDER"
        assert criterion.source
        assert criterion.source_url.startswith("https://")
        assert criterion.passage


@pytest.fixture
def collection():
    try:
        collection = get_criteria_collection(TEST_COLLECTION)
    except Exception:
        pytest.skip("Chroma is not running. Start it with: docker compose up -d")
    yield collection
    get_chroma_client().delete_collection(TEST_COLLECTION)


def test_load_is_repeatable_and_removes_old_criteria(collection):
    library = load_library()
    load_into_chroma(collection, library)
    load_into_chroma(collection, library)
    assert collection.count() == len(library)

    load_into_chroma(collection, library[:-1])
    assert collection.count() == len(library) - 1


def test_load_keeps_the_exact_passage_and_label(collection):
    library = load_library()
    load_into_chroma(collection, library)

    saved = collection.get(ids=[library[0].id])
    assert saved["documents"] == [library[0].passage]
    assert saved["metadatas"][0]["status"] == "PLACEHOLDER"


def test_search_returns_library_ids_with_the_closest_match_first(collection):
    library = load_library()
    load_into_chroma(collection, library)

    # This proves search works. It does not measure how well it finds issues in real text.
    results = search_criteria(collection, library[0].passage, count=3)

    assert results[0] == library[0].id
    assert len(results) == 3
