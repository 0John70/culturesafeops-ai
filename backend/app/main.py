from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.data.audit import list_audit_entries
from app.data.stores import get_shared_database

DISCLAIMER = "This role is simulated; outputs are not community-approved."

app = FastAPI(title="CultureSafeOps AI backend")


@app.exception_handler(PyMongoError)
def database_unavailable(request: Request, error: PyMongoError) -> JSONResponse:
    # Here rather than in each endpoint, because the first connection is made
    # before the endpoint runs.
    return JSONResponse(
        status_code=503, content={"detail": "The database is not available"}
    )


@app.get("/api/health")
def health() -> dict[str, str]:
    """Test endpoint the frontend calls to confirm the two apps can talk."""
    return {"status": "ok"}


@app.get("/api/audit")
def audit_log(database: Annotated[Database, Depends(get_shared_database)]) -> dict:
    """The audit trail. Blocked entries are a record, so a UI must not show them as advice."""
    return {"disclaimer": DISCLAIMER, "entries": list_audit_entries(database)}
