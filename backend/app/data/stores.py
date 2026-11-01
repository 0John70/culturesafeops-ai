"""Connections to the two local stores started by docker-compose.yml.

MongoDB holds documents, findings, statuses and reviewer decisions.
Chroma holds the criteria library.
"""

import os

import chromadb
from pymongo import MongoClient
from pymongo.database import Database

DATABASE_NAME = "culturesafeops"
CRITERIA_COLLECTION = "criteria"


def get_database(name: str = DATABASE_NAME) -> Database:
    url = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
    # tz_aware: return timestamps in UTC. Otherwise MongoDB drops the timezone.
    client = MongoClient(url, tz_aware=True, serverSelectionTimeoutMS=3000)
    return client[name]


def set_up_database(database: Database) -> None:
    """Safe to run repeatedly. MongoDB creates a collection on its first write."""
    database["findings"].create_index("document_id")
    database["findings"].create_index("status")


def get_chroma_client():
    return chromadb.HttpClient(
        host=os.getenv("CHROMA_HOST", "localhost"),
        port=int(os.getenv("CHROMA_PORT", "8001")),
    )


def get_criteria_collection(name: str = CRITERIA_COLLECTION):
    return get_chroma_client().get_or_create_collection(name)
