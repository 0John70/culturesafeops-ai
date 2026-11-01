"""Turns an uploaded PDF into stored text chunks. Selectable-text PDFs only; OCR is future work."""

import io
import re
import uuid
from datetime import datetime, timezone

from pydantic import BaseModel
from pymongo.database import Database
from pypdf import PdfReader

MAX_CHUNK_CHARACTERS = 1000
# Fewer characters than this across the whole file means there is no real text to review.
MIN_TEXT_CHARACTERS = 20


class PdfRejected(Exception):
    """The file cannot be used. The message is written for the person uploading it."""


class Chunk(BaseModel):
    index: int
    page: int
    text: str


def extract_pages(pdf_bytes: bytes) -> list[str]:
    if not pdf_bytes.startswith(b"%PDF-"):
        raise PdfRejected("This file is not a PDF.")
    # pypdf raises many different errors on damaged files, so catch them all here.
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        if reader.is_encrypted:
            raise PdfRejected("This PDF is password-protected. Remove the password and try again.")
        pages = [page.extract_text() or "" for page in reader.pages]
    except PdfRejected:
        raise
    except Exception:
        raise PdfRejected("This PDF could not be read. The file may be damaged.")

    if sum(len(re.sub(r"\s", "", page)) for page in pages) < MIN_TEXT_CHARACTERS:
        raise PdfRejected(
            "This PDF has no selectable text. It may be a scan. Scanned documents are not supported."
        )
    return pages


def _split_long_sentence(sentence: str) -> list[str]:
    pieces, current = [], ""
    for word in sentence.split(" "):
        if current and len(current) + 1 + len(word) > MAX_CHUNK_CHARACTERS:
            pieces.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    return pieces + [current]


def chunk_pages(pages: list[str]) -> list[Chunk]:
    """Keeps sentences whole where possible, so a quote is usually inside one chunk."""
    chunks: list[Chunk] = []

    def add(page: int, text: str) -> None:
        chunks.append(Chunk(index=len(chunks), page=page, text=text))

    for page_number, page_text in enumerate(pages, start=1):
        current = ""
        for sentence in re.split(r"(?<=[.!?])\s+", page_text.strip()):
            sentence = re.sub(r"\s+", " ", sentence).strip()
            for piece in _split_long_sentence(sentence):
                if not piece:
                    continue
                if current and len(current) + 1 + len(piece) > MAX_CHUNK_CHARACTERS:
                    add(page_number, current)
                    current = piece
                else:
                    current = f"{current} {piece}".strip()
        if current:
            add(page_number, current)
    return chunks


def save_document(database: Database, filename: str | None, pdf_bytes: bytes) -> dict:
    """The original file is not kept, and is never changed. Only its text is stored."""
    pages = extract_pages(pdf_bytes)
    chunks = chunk_pages(pages)
    document = {
        "_id": str(uuid.uuid4()),
        "filename": filename,
        "page_count": len(pages),
        "pages_without_text": [i for i, page in enumerate(pages, start=1) if not page.strip()],
        "chunks": [chunk.model_dump() for chunk in chunks],
        "uploaded_at": datetime.now(timezone.utc),
    }
    database["documents"].insert_one(document)
    return document


def get_document(database: Database, document_id: str) -> dict | None:
    return database["documents"].find_one({"_id": document_id})
