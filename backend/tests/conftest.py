import pytest
from pymongo.errors import PyMongoError

from app.data.stores import get_database, set_up_database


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
