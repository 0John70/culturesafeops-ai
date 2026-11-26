from app.agents.agents import RecommendationReply
from app.agents.baseline import make_baseline
from app.agents.llm import FakeProvider, LLMInvalidReply

# Synthetic text written for these tests.
TEXT = "Take the analgesic as directed. Call the clinic if you feel unwell."


class StubCollection:
    """Stands in for Chroma, so these tests need no database or embedding model."""

    def __init__(self, ids):
        self.ids, self.asked = ids, None

    def query(self, query_texts, n_results):
        self.asked = (query_texts, n_results)
        return {"ids": [self.ids[:n_results]]}


class RecordingProvider(FakeProvider):
    def __init__(self, error=None):
        super().__init__()
        self.system, self.error = None, error

    def _ask(self, system, prompt, schema):
        self.system = system
        if self.error:
            raise self.error
        return super()._ask(system, prompt, schema)


def test_baseline_puts_only_the_retrieved_criteria_in_the_prompt():
    provider = RecordingProvider()
    collection = StubCollection(["WCAG-3.1.3", "STYLE-01"])

    make_baseline(provider, collection)(TEXT, "doc")

    assert collection.asked[0] == [TEXT]
    assert "WCAG-3.1.3" in provider.system and "STYLE-01" in provider.system
    assert "WCAG-2.4.4" not in provider.system  # in the library, but not retrieved


def test_baseline_returns_problems_in_the_same_shape_as_the_agents():
    problems = make_baseline(FakeProvider(), StubCollection(["WCAG-3.1.3"]))(TEXT, "doc")

    assert problems == [
        {
            "criterion_id": "WCAG-3.1.3",
            "quoted_passage": "Take the analgesic as directed",
            "proposed_change": "Fake LLM: explain the medical term in plain language.",
        }
    ]
    RecommendationReply(issues=problems)  # valid in the agents' reply format


def test_baseline_invalid_reply_is_recorded_as_blocked():
    provider = RecordingProvider(error=LLMInvalidReply("bad format"))

    problems = make_baseline(provider, StubCollection(["WCAG-3.1.3"]))(TEXT, "doc")

    assert problems == [{"block_reason": "invalid_reply"}]
