from datetime import datetime, timezone

import pytest
from pydantic import ValidationError
from pymongo.errors import PyMongoError

from app.data.findings import Finding, get_finding, save_finding
from app.data.stores import get_database, set_up_database


def make_finding(**changes) -> Finding:
    # Synthetic values only.
    values = {
        "id": "finding-1",
        "document_id": "doc-1",
        "criterion_id": "WCAG-3.1.3",
        "quoted_passage": "Take the analgesic as directed",
        "proposed_change": "Suggestion: say 'pain medicine'.",
        "critic_verdict": "supported",
        "status": "pending",
    }
    return Finding(**{**values, **changes})


@pytest.fixture
def database():
    """A separate test database, so tests never touch the development data."""
    database = get_database("culturesafeops_test")
    try:
        database.client.drop_database(database.name)
    except PyMongoError:
        pytest.skip("MongoDB is not running. Start it with: docker compose up -d")
    set_up_database(database)
    yield database
    database.client.drop_database(database.name)


def test_status_outside_the_allowed_list_is_refused():
    with pytest.raises(ValidationError):
        make_finding(status="published")


def test_timestamp_without_a_timezone_is_refused():
    with pytest.raises(ValidationError):
        make_finding(timestamp=datetime(2026, 11, 1, 12, 0))


def test_write_and_read_one_finding(database):
    finding = make_finding(
        timestamp=datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
    )
    save_finding(database, finding)

    assert get_finding(database, "finding-1") == finding


def test_saving_the_same_id_updates_the_finding(database):
    save_finding(database, make_finding())
    save_finding(database, make_finding(status="approved", reviewer="Test Reviewer"))

    saved = get_finding(database, "finding-1")
    assert saved.status == "approved"
    assert saved.reviewer == "Test Reviewer"
    assert database["findings"].count_documents({}) == 1


def test_missing_finding_returns_none(database):
    assert get_finding(database, "no-such-finding") is None
