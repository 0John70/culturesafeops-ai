"""The audit trail: a permanent record of every status a finding reaches.

Entries are only ever added. This file has no way to change or delete one, and a
finding's latest state stays in the findings collection. Nothing in MongoDB itself
prevents editing, so this is a rule of the code, not tamper-proofing.
"""

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.data.criteria import load_library
from app.data.findings import Finding

SOURCES = {criterion.id: criterion.source for criterion in load_library()}


def add_audit_entry(database: Database, finding: Finding) -> None:
    # One entry per finding per status. If a step re-runs after a failure, the
    # original entry and its timestamp are kept.
    entry = finding.model_dump(exclude={"id"})
    entry["_id"] = f"{finding.id}:{finding.status}"
    entry["finding_id"] = finding.id
    try:
        database["audit_log"].insert_one(entry)
    except DuplicateKeyError:
        pass


def list_audit_entries(database: Database, document_id: str | None = None) -> list[dict]:
    """Oldest first, with the published source of each cited criterion."""
    query = {"document_id": document_id} if document_id else {}
    entries = database["audit_log"].find(query, {"_id": 0}).sort([("timestamp", 1), ("_id", 1)])
    return [
        {**entry, "criterion_source": SOURCES.get(entry.get("criterion_id"))}
        for entry in entries
    ]
