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


# A short line with no full stop, followed by a line starting with a capital or digit,
# is read as a heading or form label ("Risks", "Name: ____"), not part of the next sentence.
HEADING_MAX_CHARACTERS = 60


def _is_heading(line: str, next_line: str) -> bool:
    return (
        len(line) <= HEADING_MAX_CHARACTERS
        and not re.search(r"[.!?;,]$", line)
        and bool(re.match(r"[A-Z0-9]", next_line))
    )


def _units(page_text: str) -> list[tuple[str, bool]]:
    """The page as (text, is_heading) pieces: headings on their own, other text as sentences."""
    lines = [line.strip() for line in page_text.splitlines() if line.strip()]
    units: list[tuple[str, bool]] = []
    paragraph: list[str] = []

    def end_paragraph() -> None:
        text = " ".join(paragraph)
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            sentence = re.sub(r"\s+", " ", sentence).strip()
            units.extend((piece, False) for piece in _split_long_sentence(sentence) if piece)
        paragraph.clear()

    for number, line in enumerate(lines):
        next_line = lines[number + 1] if number + 1 < len(lines) else ""
        if _is_heading(line, next_line):
            end_paragraph()
            units.append((re.sub(r"\s+", " ", line), True))
        else:
            paragraph.append(line)
    end_paragraph()
    return units


def chunk_pages(pages: list[str]) -> list[Chunk]:
    """Keeps sentences whole where possible, so a quote is usually inside one chunk.
    Headings stay on their own line, so they are not read as the start of a sentence."""
    chunks: list[Chunk] = []

    def add(page: int, text: str) -> None:
        chunks.append(Chunk(index=len(chunks), page=page, text=text))

    for page_number, page_text in enumerate(pages, start=1):
        current, previous_was_heading = "", False
        for piece, is_heading in _units(page_text):
            # The citation check ignores line breaks, so they only help the reader.
            separator = "\n" if is_heading or previous_was_heading else " "
            if current and len(current) + 1 + len(piece) > MAX_CHUNK_CHARACTERS:
                add(page_number, current)
                current = piece
            else:
                current = f"{current}{separator}{piece}" if current else piece
            previous_was_heading = is_heading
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
