"""Turns each .txt file in this folder into a selectable-text PDF next to it.

Run from backend/: python -m eval.synthetic.make_pdfs (no extra packages needed).
Lines starting with "# " become bold headings. Use plain ASCII text only: the PDF
uses the standard Helvetica font, which has no curly quotes or dashes.
"""

import textwrap
from pathlib import Path

FOLDER = Path(__file__).parent
PAGE_WIDTH, PAGE_HEIGHT, MARGIN = 595, 842, 56  # A4, in points
LINES_PER_PAGE = 46
WRAP_AT = 88  # characters per line of 11 pt Helvetica across the page


def layout(text: str) -> list[list[tuple[str, str]]]:
    """Splits the text into pages of (font, line) pairs."""
    lines: list[tuple[str, str]] = []
    for paragraph in text.splitlines():
        if paragraph.startswith("# "):
            lines += [("F1", ""), ("F2", paragraph[2:])]
        elif paragraph.strip():
            lines += [("F1", line) for line in textwrap.wrap(paragraph, WRAP_AT)]
    return [lines[i : i + LINES_PER_PAGE] for i in range(0, len(lines), LINES_PER_PAGE)]


def escape(line: str) -> str:
    return line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def page_stream(lines: list[tuple[str, str]]) -> str:
    commands = ["BT", f"{MARGIN} {PAGE_HEIGHT - MARGIN} Td", "16 TL"]
    for font, line in lines:
        size = 14 if font == "F2" else 11
        commands.append(f"/{font} {size} Tf T* ({escape(line)}) Tj")
    commands.append("ET")
    return "\n".join(commands)


def build_pdf(text: str, title: str) -> bytes:
    pages = layout(text)
    objects = [
        "<< /Type /Catalog /Pages 2 0 R /Lang (en-AU) >>",
        "",  # page list, filled in below
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        f"<< /Title ({escape(title)}) >>",
    ]
    kids = []
    for lines in pages:
        number = len(objects) + 1
        kids.append(f"{number} 0 R")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
            f"/Contents {number + 1} 0 R /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>"
        )
        stream = page_stream(lines)
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"

    pdf, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n{body}\nendobj\n"
    xref = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    pdf += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    pdf += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 5 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return pdf.encode("latin-1")


def main() -> None:
    for source in sorted(FOLDER.glob("*.txt")):
        text = source.read_text()
        title = text.splitlines()[0].removeprefix("# ")
        source.with_suffix(".pdf").write_bytes(build_pdf(text, title))
        print(f"wrote {source.with_suffix('.pdf').name}")


if __name__ == "__main__":
    main()
