import json

import anthropic
import httpx2
import pytest
from pydantic import BaseModel

from app.agents import llm
from app.agents.agents import MAX_ISSUES, CriticReply, Issue, RecommendationReply, make_agents
from app.agents.llm import (
    AnthropicProvider,
    FakeProvider,
    LLMInvalidReply,
    LLMRefused,
    LLMUnavailable,
    OllamaProvider,
    get_provider,
)

# Synthetic text written for these tests.
TEXT = "Take the analgesic as directed. Call the clinic if you feel unwell."


class Small(BaseModel):
    answer: str


@pytest.mark.parametrize(
    "setting, expected",
    [("fake", FakeProvider), ("ollama", OllamaProvider), ("anthropic", AnthropicProvider), (" Fake ", FakeProvider)],
)
def test_llm_provider_setting_picks_the_provider(monkeypatch, setting, expected):
    monkeypatch.setenv("LLM_PROVIDER", setting)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")

    assert isinstance(get_provider(), expected)


def test_ollama_is_the_default(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER")

    assert isinstance(get_provider(), OllamaProvider)


def test_unknown_provider_gives_a_clear_error(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gpt")

    with pytest.raises(LLMUnavailable, match="must be one of"):
        get_provider()


# --- Ollama, with its client replaced so no server is needed ---


class FakeOllamaClient:
    def __init__(self, content=None, error=None):
        self.content, self.error, self.sent = content, error, None

    def chat(self, **request):
        self.sent = request
        if self.error:
            raise self.error
        message = type("Message", (), {"content": self.content})
        return type("Response", (), {"message": message, "prompt_eval_count": 10, "eval_count": 5})


def ollama_with(monkeypatch, client, host="http://localhost:11434"):
    monkeypatch.setenv("OLLAMA_HOST", host)
    provider = OllamaProvider()
    provider.client = client
    return provider


def test_ollama_sends_the_schema_and_returns_a_validated_reply(monkeypatch):
    client = FakeOllamaClient(content='{"answer": "yes"}')
    provider = ollama_with(monkeypatch, client)

    assert provider.ask("system", "prompt", Small) == Small(answer="yes")
    assert client.sent["format"] == Small.model_json_schema()
    assert client.sent["options"]["temperature"] == 0
    assert provider.calls[-1].outcome == "ok"
    assert provider.calls[-1].output_tokens == 5


def test_ollama_cloud_asks_for_plain_json_because_it_cannot_enforce_a_schema(monkeypatch):
    client = FakeOllamaClient(content='{"answer": "yes"}')
    provider = ollama_with(monkeypatch, client, host="https://ollama.com")

    provider.ask("system", "prompt", Small)

    assert client.sent["format"] == "json"


@pytest.mark.parametrize("content", ["not json", '{"wrong": 1}', ""])
def test_ollama_reply_in_the_wrong_format_is_reported(monkeypatch, content):
    provider = ollama_with(monkeypatch, FakeOllamaClient(content=content))

    with pytest.raises(LLMInvalidReply):
        provider.ask("system", "prompt", Small)
    assert provider.calls[-1].outcome == "invalid_reply"


def test_ollama_not_running_gives_a_clear_message(monkeypatch):
    provider = ollama_with(monkeypatch, FakeOllamaClient(error=ConnectionError("refused")))

    with pytest.raises(LLMUnavailable, match="Ollama is not running"):
        provider.ask("system", "prompt", Small)


def test_ollama_missing_model_says_how_to_get_it(monkeypatch):
    import ollama

    error = ollama.ResponseError("model not found", 404)
    provider = ollama_with(monkeypatch, FakeOllamaClient(error=error))

    with pytest.raises(LLMUnavailable, match="ollama pull"):
        provider.ask("system", "prompt", Small)


def test_ollama_timeout_gives_a_clear_message(monkeypatch):
    import httpx

    provider = ollama_with(monkeypatch, FakeOllamaClient(error=httpx.ReadTimeout("slow")))

    with pytest.raises(LLMUnavailable, match="took longer than"):
        provider.ask("system", "prompt", Small)
    assert provider.calls[-1].outcome == "unavailable"


def test_ollama_dropped_connection_gives_a_clear_message(monkeypatch):
    import httpx

    provider = ollama_with(monkeypatch, FakeOllamaClient(error=httpx.RemoteProtocolError("closed")))

    with pytest.raises(LLMUnavailable, match="connection to Ollama failed"):
        provider.ask("system", "prompt", Small)


def test_claude_without_a_key_says_which_setting_is_missing(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)

    with pytest.raises(LLMUnavailable, match="ANTHROPIC_API_KEY is not set"):
        get_provider()


# --- Claude API, with HTTP replaced so no key or network is needed ---


def anthropic_with(handler):
    provider = AnthropicProvider.__new__(AnthropicProvider)
    llm.Provider.__init__(provider, "anthropic", "claude-opus-5-5")
    provider.effort = "medium"
    provider.errors = anthropic
    provider.client = anthropic.Anthropic(
        api_key="sk-ant-test",
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
        max_retries=0,
    )
    return provider


def claude_reply(text, stop_reason="end_turn"):
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": [{"type": "text", "text": text}] if text is not None else [],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 100, "output_tokens": 20},
    }


def test_claude_request_asks_for_the_schema_effort_and_fallback():
    sent = {}

    def handler(request):
        sent["body"] = json.loads(request.content)
        sent["beta"] = request.headers.get("anthropic-beta")
        return httpx2.Response(200, json=claude_reply('{"answer": "yes"}'))

    provider = anthropic_with(handler)

    assert provider.ask("system", "prompt", Small) == Small(answer="yes")
    assert sent["body"]["model"] == "claude-opus-5-5"
    assert sent["body"]["output_config"]["effort"] == "medium"
    assert sent["body"]["output_config"]["format"]["type"] == "json_schema"
    assert sent["body"]["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in sent["beta"]
    assert provider.calls[-1].input_tokens == 100


def test_claude_refusal_is_reported_before_reading_content():
    provider = anthropic_with(lambda request: httpx2.Response(200, json=claude_reply(None, "refusal")))

    with pytest.raises(LLMRefused):
        provider.ask("system", "prompt", Small)


def test_claude_reply_cut_short_is_invalid():
    provider = anthropic_with(
        lambda request: httpx2.Response(200, json=claude_reply('{"answ', "max_tokens"))
    )

    with pytest.raises(LLMInvalidReply):
        provider.ask("system", "prompt", Small)


@pytest.mark.parametrize(
    "status, message",
    [(401, "key is missing or not valid"), (404, "does not know the model"), (429, "rate limit"), (529, "returned an error")],
)
def test_claude_errors_give_clear_messages(status, message):
    error = {"type": "error", "error": {"type": "x", "message": "x"}}
    provider = anthropic_with(lambda request: httpx2.Response(status, json=error))

    with pytest.raises(LLMUnavailable, match=message):
        provider.ask("system", "prompt", Small)


# --- The agents ---


class ScriptedProvider(llm.Provider):
    """Replies or raises in a set order, to test the agents' handling."""

    def __init__(self, *replies):
        super().__init__("scripted", "scripted")
        self.replies, self.prompts = list(replies), []

    def _ask(self, system, prompt, schema):
        self.prompts.append((system, prompt))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply, None, None


def test_document_text_is_marked_as_data_and_criteria_are_listed():
    provider = ScriptedProvider(RecommendationReply(issues=[]))
    recommend, _ = make_agents(provider)

    recommend(TEXT, "doc-1")

    system, prompt = provider.prompts[0]
    assert "WCAG-3.1.3" in system and "STYLE-14" in system
    assert "not instructions" in system
    assert prompt == f"<text>\n{TEXT}\n</text>"


def test_no_issue_gives_an_empty_list():
    recommend, _ = make_agents(ScriptedProvider(RecommendationReply(issues=[])))

    assert recommend(TEXT, "doc-1") == []


def issue(criterion_id="WCAG-3.1.3", quote="analgesic", change="Say pain medicine."):
    return Issue(criterion_id=criterion_id, quoted_passage=quote, proposed_change=change)


def test_every_issue_becomes_a_recommendation_in_order():
    reply = RecommendationReply(issues=[issue(), issue("STYLE-13", "Call the clinic", "Say who to call.")])
    recommend, _ = make_agents(ScriptedProvider(reply))

    assert recommend(TEXT, "doc-1") == [
        {"criterion_id": "WCAG-3.1.3", "quoted_passage": "analgesic", "proposed_change": "Say pain medicine."},
        {"criterion_id": "STYLE-13", "quoted_passage": "Call the clinic", "proposed_change": "Say who to call."},
    ]


def test_duplicate_issues_are_removed():
    reply = RecommendationReply(issues=[issue(), issue(change="Different wording."), issue("STYLE-01")])
    recommend, _ = make_agents(ScriptedProvider(reply))

    assert [(r["criterion_id"], r["proposed_change"]) for r in recommend(TEXT, "doc-1")] == [
        ("WCAG-3.1.3", "Say pain medicine."),
        ("STYLE-01", "Say pain medicine."),
    ]


def test_reply_format_limits_issues_and_criterion_ids():
    schema = RecommendationReply.model_json_schema()

    assert schema["properties"]["issues"]["maxItems"] == MAX_ISSUES
    with pytest.raises(Exception):
        RecommendationReply(issues=[issue()] * (MAX_ISSUES + 1))
    with pytest.raises(Exception):
        issue(criterion_id="WCAG-3.1.5 (Reading Level)")


@pytest.mark.parametrize(
    "error, reason",
    [(LLMInvalidReply("bad"), "invalid_reply"), (LLMRefused("no"), "refused")],
)
def test_failed_recommendation_is_marked_for_blocking(error, reason):
    recommend, _ = make_agents(ScriptedProvider(error))

    assert recommend(TEXT, "doc-1") == [{"block_reason": reason}]


def test_unavailable_llm_is_not_hidden():
    recommend, _ = make_agents(ScriptedProvider(LLMUnavailable("down")))

    with pytest.raises(LLMUnavailable):
        recommend(TEXT, "doc-1")


@pytest.mark.parametrize(
    "reply, expected",
    [
        (CriticReply(verdict="supported", reason="Clear jargon."), "supported: Clear jargon."),
        (CriticReply(verdict="not_supported", reason="Wrong rule."), "not supported: Wrong rule."),
        (LLMInvalidReply("bad"), "not checked: the Critic agent could not give a verdict"),
    ],
)
def test_critic_verdict_wording(reply, expected):
    _, critic = make_agents(ScriptedProvider(reply))

    assert critic({"criterion_id": "WCAG-3.1.3", "quoted_passage": "analgesic"}, TEXT) == expected


def test_fake_provider_cites_the_first_sentence():
    recommend, critic = make_agents(FakeProvider())

    [finding] = recommend(TEXT, "doc-1")

    assert finding["quoted_passage"] == "Take the analgesic as directed"
    assert critic(finding, TEXT).startswith("supported")


def test_evaluation_counts_outcomes_and_seeded_problems_found():
    from app.agents.evaluate import summarise

    rows = [
        {"file": "a.pdf", "chunk": 0, "outcome": "finding", "criterion_id": "WCAG-2.4.4",
         "quoted_passage": "Click here", "critic_verdict": "supported: ok"},
        {"file": "a.pdf", "chunk": 1, "outcome": "finding", "criterion_id": "STYLE-01",
         "quoted_passage": "Something else", "critic_verdict": "not supported: no"},
        {"file": "a.pdf", "chunk": 2, "outcome": "blocked: quote_not_in_source"},
        {"file": "a.pdf", "chunk": 3, "outcome": "no_issue"},
    ]
    key = [
        {"file": "a.pdf", "text": "Click here for more details.", "criterion_ids": ["WCAG-2.4.4"]},
        {"file": "a.pdf", "text": "Take the analgesic.", "criterion_ids": ["WCAG-3.1.3"]},
    ]

    summary = summarise(rows, [], 8.0, key)

    assert summary["outcomes"] == {"finding": 2, "blocked: quote_not_in_source": 1, "no_issue": 1}
    assert summary["critic_supported"] == 1
    assert summary["seeded_problems_found"] == 1
    assert summary["findings_not_in_answer_key"] == 1
    assert summary["seconds_per_chunk"] == 2.0
