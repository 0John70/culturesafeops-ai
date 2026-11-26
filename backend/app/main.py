import logging
import os
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.agents.llm import LLMUnavailable
from app.agents.review_flow import (
    FindingNotFound,
    ReviewFlowError,
    build_saved_graph,
    chunks_checked,
    get_agents,
    review_document,
    submit_decision,
)
from app.data.audit import SOURCES, list_audit_entries
from app.data.documents import PdfRejected, get_document, save_document
from app.data.findings import Finding, get_finding, list_reviewable_findings
from app.data.stores import get_shared_database

DISCLAIMER = "This role is simulated; outputs are not community-approved."
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

DatabaseDep = Annotated[Database, Depends(get_shared_database)]

app = FastAPI(title="CultureSafeOps AI backend")
logger = logging.getLogger(__name__)


# Registered before CORS on purpose: middleware added later wraps it, so this error
# reply still gets CORS headers. Without them the browser hides the reply and the
# page wrongly says the backend could not be reached.
@app.middleware("http")
async def unexpected_error(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception:
        logger.exception("Unexpected error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Something went wrong on the server. The error has been logged."},
        )


# The browser blocks calls from the frontend to this different address without this.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(PyMongoError)
def database_unavailable(request: Request, error: PyMongoError) -> JSONResponse:
    # Here rather than in each endpoint, because the first connection is made
    # before the endpoint runs.
    return JSONResponse(
        status_code=503, content={"detail": "The database is not available"}
    )


@app.exception_handler(LLMUnavailable)
def llm_unavailable(request: Request, error: LLMUnavailable) -> JSONResponse:
    # Chunks finished before the failure are kept. Running the review again carries on.
    return JSONResponse(status_code=503, content={"detail": str(error)})


AgentsDep = Annotated[tuple, Depends(get_agents)]


def get_review_graph(database: DatabaseDep, agents: AgentsDep):
    return build_saved_graph(database, critic=agents[1])


GraphDep = Annotated[object, Depends(get_review_graph)]


class Decision(BaseModel):
    action: Literal["approve", "edit", "reject"]
    # Stripped first, so a name of only spaces counts as missing and is refused.
    reviewer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    proposed_change: Annotated[str, StringConstraints(strip_whitespace=True)] | None = None


def _finding_response(finding: Finding) -> dict:
    return {
        **finding.model_dump(exclude={"block_reason"}),
        "criterion_source": SOURCES.get(finding.criterion_id),
    }


def _document_response(document: dict) -> dict:
    return {
        "document_id": document["_id"],
        "filename": document["filename"],
        "page_count": document["page_count"],
        "pages_without_text": document["pages_without_text"],
        "chunk_count": len(document["chunks"]),
    }


@app.get("/api/health")
def health() -> dict[str, str]:
    """Test endpoint the frontend calls to confirm the two apps can talk."""
    return {"status": "ok"}


@app.post("/api/documents", status_code=201)
def upload_document(file: UploadFile, database: DatabaseDep) -> dict:
    pdf_bytes = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(pdf_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="This file is larger than the 10 MB limit.")
    try:
        document = save_document(database, file.filename, pdf_bytes)
    except PdfRejected as rejected:
        raise HTTPException(status_code=422, detail=str(rejected))
    return _document_response(document)


@app.get("/api/documents/{document_id}")
def document_details(document_id: str, database: DatabaseDep) -> dict:
    document = get_document(database, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return _document_response(document)


@app.post("/api/documents/{document_id}/review")
def review(document_id: str, database: DatabaseDep, graph: GraphDep, agents: AgentsDep) -> dict:
    """Runs the agents on every chunk, then returns the findings waiting for a reviewer."""
    document = get_document(database, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    review_document(graph, document, database, recommend=agents[0])
    return document_findings(document_id, database)


@app.get("/api/documents/{document_id}/progress")
def review_progress(document_id: str, database: DatabaseDep) -> dict:
    """Polled by the frontend while a review runs, to show how far it has got."""
    document = get_document(database, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "chunk_count": len(document["chunks"]),
        "chunks_checked": chunks_checked(database, document_id),
    }


@app.get("/api/documents/{document_id}/findings")
def document_findings(document_id: str, database: DatabaseDep) -> dict:
    findings = list_reviewable_findings(database, document_id)
    return {
        "disclaimer": DISCLAIMER,
        "findings": [_finding_response(finding) for finding in findings],
    }


@app.post("/api/findings/{finding_id}/decision")
def decide(
    finding_id: str, decision: Decision, database: DatabaseDep, graph: GraphDep
) -> dict:
    try:
        result = submit_decision(graph, finding_id, decision.model_dump(exclude_none=True))
    except FindingNotFound:
        raise HTTPException(status_code=404, detail="Finding not found")
    except ReviewFlowError:
        raise HTTPException(status_code=409, detail="This finding is not waiting for a decision")
    # An invalid decision pauses the review again, with the error in the interrupt.
    if "__interrupt__" in result:
        raise HTTPException(status_code=422, detail=result["__interrupt__"][0].value["error"])
    return _finding_response(get_finding(database, finding_id))


@app.get("/api/audit")
def audit_log(database: DatabaseDep, document_id: str | None = None) -> dict:
    """The audit trail, for all documents or one. Blocked entries are a record, so a UI
    must not show them as advice."""
    return {"disclaimer": DISCLAIMER, "entries": list_audit_entries(database, document_id)}
