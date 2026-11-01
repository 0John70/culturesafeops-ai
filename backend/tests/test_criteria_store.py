import pytest

from app.data.stores import get_chroma_client, get_criteria_collection

TEST_COLLECTION = "criteria_test"


def test_criteria_collection_can_store_and_return_a_record():
    try:
        collection = get_criteria_collection(TEST_COLLECTION)
    except Exception:
        pytest.skip("Chroma is not running. Start it with: docker compose up -d")

    try:
        # Embeddings are given directly here. The real library needs an embedding
        # model, which the criteria library card chooses.
        collection.add(
            ids=["WCAG-3.1.3"],
            documents=["PLACEHOLDER test text"],
            embeddings=[[0.1, 0.2, 0.3]],
        )
        assert collection.get(ids=["WCAG-3.1.3"])["documents"] == [
            "PLACEHOLDER test text"
        ]
    finally:
        get_chroma_client().delete_collection(TEST_COLLECTION)
