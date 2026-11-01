from datetime import datetime, timezone
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field
from pymongo.database import Database


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Finding(BaseModel):
    id: str
    document_id: str
    # Empty only on a blocked finding, where an agent's reply may have left them out.
    criterion_id: str | None = None
    quoted_passage: str | None = None
    proposed_change: str | None = None
    critic_verdict: str | None = None
    status: Literal["blocked", "pending", "approved", "edited", "rejected"]
    reviewer: str | None = None  # empty until a reviewer decides
    block_reason: str | None = None  # why the citation check failed
    timestamp: AwareDatetime = Field(default_factory=_now)


def save_finding(database: Database, finding: Finding) -> None:
    """Creates the finding, or overwrites it if the id already exists."""
    # MongoDB's own id field is _id, so the finding's id is stored there.
    record = finding.model_dump(exclude={"id"})
    database["findings"].replace_one({"_id": finding.id}, record, upsert=True)


def get_finding(database: Database, finding_id: str) -> Finding | None:
    record = database["findings"].find_one({"_id": finding_id})
    if record is None:
        return None
    return Finding(id=record.pop("_id"), **record)


def list_reviewable_findings(database: Database, document_id: str) -> list[Finding]:
    """Blocked findings are left out here, so they can never be shown as advice."""
    records = database["findings"].find(
        {"document_id": document_id, "status": {"$ne": "blocked"}}
    )
    return [Finding(id=record.pop("_id"), **record) for record in records]
