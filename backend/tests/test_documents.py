import io

import pytest
from pypdf import PdfWriter

from app.data.documents import (
    MAX_CHUNK_CHARACTERS,
    PdfRejected,
    chunk_pages,
    extract_pages,
    save_document,
)
from tests.conftest import make_pdf

# Synthetic text written for these tests.
TEXT = "Take the analgesic as directed. Call the clinic if you feel unwell."


def test_extracts_text_page_by_page():
    pages = extract_pages(make_pdf(TEXT, "Second page of the sheet goes here."))

    assert len(pages) == 2
    assert "analgesic" in pages[0]
    assert "Second page" in pages[1]


@pytest.mark.parametrize(
    "data, message",
    [
        (b"plain text, not a pdf", "not a PDF"),
        (b"%PDF-1.4 damaged", "could not be read"),
        (make_pdf(""), "no selectable text"),
    ],
)
def test_unusable_files_are_rejected_with_a_clear_message(data, message):
    with pytest.raises(PdfRejected, match=message):
        extract_pages(data)


def test_page_with_no_text_is_rejected_when_made_by_a_real_pdf_library():
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    output = io.BytesIO()
    writer.write(output)

    with pytest.raises(PdfRejected, match="no selectable text"):
        extract_pages(output.getvalue())


def test_password_protected_pdf_is_rejected():
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt("secret")
    output = io.BytesIO()
    writer.write(output)

    with pytest.raises(PdfRejected, match="password"):
        extract_pages(output.getvalue())


def test_chunks_keep_sentences_whole_and_record_the_page():
    sentence = "This is one whole synthetic sentence for the test. "
    chunks = chunk_pages([sentence * 40, "A short second page."])

    assert len(chunks) > 2
    assert [chunk.index for chunk in chunks] == list(range(len(chunks)))
    assert chunks[-1].page == 2
    for chunk in chunks:
        assert len(chunk.text) <= MAX_CHUNK_CHARACTERS
        assert chunk.text.endswith(".")


def test_a_very_long_sentence_is_split_without_losing_words():
    words = ["word"] * 600
    chunks = chunk_pages([" ".join(words)])

    assert len(chunks) > 1
    assert all(len(chunk.text) <= MAX_CHUNK_CHARACTERS for chunk in chunks)
    assert " ".join(chunk.text for chunk in chunks).split(" ") == words


def test_headings_and_form_labels_stay_on_their_own_line():
    page = "Risks\nRisks include bleeding.\nName: ______\nMRN: ______\nSection 7\nWe will write to you."

    assert chunk_pages([page])[0].text == (
        "Risks\nRisks include bleeding.\nName: ______\nMRN: ______\nSection 7\nWe will write to you."
    )


def test_a_wrapped_sentence_is_not_mistaken_for_a_heading():
    page = "Call the clinic\nif you feel unwell. Take one tablet\nwith food."

    assert chunk_pages([page])[0].text == "Call the clinic if you feel unwell. Take one tablet with food."


def test_a_long_line_without_a_full_stop_is_not_a_heading():
    long_line = "This line is far too long to be a heading even though it has no full stop at the end"
    assert chunk_pages([f"{long_line}\nNext sentence here."])[0].text == f"{long_line} Next sentence here."


def test_line_breaks_inside_a_sentence_are_removed():
    assert chunk_pages(["Call the clinic\nif you feel unwell."])[0].text == (
        "Call the clinic if you feel unwell."
    )


def test_blank_pages_make_no_chunks_but_are_reported(database):
    document = save_document(database, "sheet.pdf", make_pdf(TEXT, ""))

    assert len(document["chunks"]) == 1
    assert document["pages_without_text"] == [2]
