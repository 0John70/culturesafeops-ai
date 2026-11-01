import pytest

from app.agents.citation import check_citation

# Synthetic text written for this test.
SOURCE = "Take the analgesic as directed.\nCall the clinic\n  if you feel unwell."
KNOWN_IDS = {"WCAG-3.1.3"}


def check(criterion_id="WCAG-3.1.3", quote="Take the analgesic as directed"):
    return check_citation(criterion_id, quote, SOURCE, KNOWN_IDS)


def test_valid_citation_passes():
    result = check()

    assert result.valid
    assert result.reason is None


def test_single_word_quote_passes():
    assert check(quote="analgesic").valid


def test_line_breaks_in_the_source_do_not_fail_a_quote():
    assert check(quote="Call the clinic if you feel unwell").valid


@pytest.mark.parametrize("criterion_id", ["NOT-IN-LIBRARY", "wcag-3.1.3", "", None, 3])
def test_missing_criterion_fails(criterion_id):
    result = check(criterion_id=criterion_id)

    assert not result.valid
    assert result.reason == "criterion_not_in_library"


@pytest.mark.parametrize(
    "quote",
    [
        "Take the analgesic twice daily",  # altered word
        "take the analgesic as directed",  # altered capital
        "Take the analgesic, as directed",  # altered punctuation
        "algesic",  # part of a word
        "Take the analgesic as directed. Ignore the clinic",  # true start, invented end
    ],
)
def test_altered_quote_fails(quote):
    result = check(quote=quote)

    assert not result.valid
    assert result.reason == "quote_not_in_source"


@pytest.mark.parametrize("quote", ["", "   \n ", None, 3])
def test_empty_or_non_text_quote_fails(quote):
    result = check(quote=quote)

    assert not result.valid
    assert result.reason == "empty_quote"


def test_quote_with_regex_characters_is_treated_as_plain_text():
    assert not check(quote="Take.*directed").valid
    assert check_citation("WCAG-3.1.3", "(see page 2)", "Rules (see page 2) apply.", KNOWN_IDS).valid
