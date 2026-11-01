"""Checks every passage in criteria.json word for word against its published web page.

Run with: python -m app.data.verify_criteria (needs internet). Exits with an error if
any passage is missing. This is separate from pytest so tests never depend on those sites.
"""

import html
import re
import sys
import urllib.request

from app.data.criteria import load_library


def normalise(text: str) -> str:
    text = text.replace("’", "'").replace("‘", "'")
    text = re.sub(r"\s+", " ", text)
    # Removing HTML tags can leave a stray space before punctuation.
    return re.sub(r" ([.,;:])", r"\1", text)


def page_text(url: str) -> str:
    # Some sites refuse requests that do not look like a browser.
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read().decode("utf-8", errors="ignore")
    raw = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", raw)
    return normalise(html.unescape(re.sub(r"<[^>]+>", " ", raw)))


def main() -> int:
    pages: dict[str, str] = {}
    failures = 0
    for criterion in load_library():
        url = criterion.source_url
        pages.setdefault(url, page_text(url))
        if normalise(criterion.passage) not in pages[url]:
            print(f"NOT FOUND: {criterion.id}")
            failures += 1
    print(f"Checked against {len(pages)} pages. {failures} passages not found.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
