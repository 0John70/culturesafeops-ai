import os

# Tests never call a real LLM, whatever backend/.env says.
os.environ["LLM_PROVIDER"] = "fake"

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


def make_pdf(*page_texts: str) -> bytes:
    """Builds a small selectable-text PDF by hand. An empty string makes a page with no text."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", "", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for text in page_texts:
        page_number = len(objects) + 1
        kids.append(f"{page_number} 0 R")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {page_number + 1} 0 R /Resources << /Font << /F1 3 0 R >> >> >>"
        )
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 50 700 Td ({escaped}) Tj ET" if text else ""
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"

    pdf = "%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n{body}\nendobj\n"
    xref = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    pdf += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    pdf += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return pdf.encode()
