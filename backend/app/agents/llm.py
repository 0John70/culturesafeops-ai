"""One small layer between the agents and whichever LLM a laptop can run.

LLM_PROVIDER picks it: "ollama" (the default), "anthropic" for the Claude API, or
"fake" for tests and for running without any LLM. Every provider has the same ask(),
so the agents never know which one they are talking to.
"""

import os
import re
import time
from dataclasses import dataclass, field
from typing import Literal, TypeVar

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

load_dotenv()  # reads backend/.env if it exists; real environment variables win

Reply = TypeVar("Reply", bound=BaseModel)

# How long one chunk may take on a local model before giving up.
OLLAMA_TIMEOUT_SECONDS = int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "300"))


class LLMError(Exception):
    """Base class. The message is written for the person using the app."""


class LLMUnavailable(LLMError):
    """The LLM could not be reached or refused the request. Nothing about this chunk is known."""


class LLMInvalidReply(LLMError):
    """The LLM answered, but not in the required format."""


class LLMRefused(LLMError):
    """The LLM declined to answer for safety reasons."""


@dataclass
class Call:
    """One request, kept for the evaluation script."""

    provider: str
    model: str
    seconds: float
    input_tokens: int | None
    output_tokens: int | None
    outcome: Literal["ok", "invalid_reply", "refused", "unavailable"]


@dataclass
class Provider:
    name: str
    model: str
    calls: list[Call] = field(default_factory=list)

    def ask(self, system: str, prompt: str, schema: type[Reply]) -> Reply:
        started = time.monotonic()
        try:
            reply, input_tokens, output_tokens = self._ask(system, prompt, schema)
        except LLMError as error:
            outcome = {
                LLMInvalidReply: "invalid_reply",
                LLMRefused: "refused",
            }.get(type(error), "unavailable")
            self.calls.append(Call(self.name, self.model, time.monotonic() - started, None, None, outcome))
            raise
        self.calls.append(
            Call(self.name, self.model, time.monotonic() - started, input_tokens, output_tokens, "ok")
        )
        return reply

    def _ask(self, system: str, prompt: str, schema: type[Reply]) -> tuple[Reply, int | None, int | None]:
        raise NotImplementedError


class OllamaProvider(Provider):
    def __init__(self) -> None:
        import ollama

        host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        super().__init__("ollama", os.getenv("OLLAMA_MODEL", "gemma4:e2b"))
        key = os.getenv("OLLAMA_API_KEY")
        headers = {"Authorization": f"Bearer {key}"} if key else None
        # Ollama's cloud does not support a schema in "format", only plain JSON.
        self.cloud = "ollama.com" in host
        self.client = ollama.Client(host=host, headers=headers, timeout=OLLAMA_TIMEOUT_SECONDS)
        self.errors = ollama

    def _ask(self, system, prompt, schema):
        try:
            response = self.client.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                format="json" if self.cloud else schema.model_json_schema(),
                # temperature 0 makes replies repeatable. The prompt plus the criteria
                # library is about 3,000 tokens, more than some models' default context.
                options={"temperature": 0, "num_ctx": 8192},
            )
        except ConnectionError:
            raise LLMUnavailable(
                "Ollama is not running. Start the Ollama app, or set LLM_PROVIDER in backend/.env."
            )
        except httpx.TimeoutException:
            # A small laptop can take minutes per chunk. Finished chunks are kept,
            # so running the review again carries on from here.
            raise LLMUnavailable(
                f"Ollama took longer than {OLLAMA_TIMEOUT_SECONDS} seconds to answer. "
                "Try again, or use a smaller model."
            )
        except httpx.HTTPError:
            raise LLMUnavailable("The connection to Ollama failed. Check that Ollama is running.")
        except self.errors.ResponseError as error:
            if error.status_code == 404:
                raise LLMUnavailable(
                    f"Ollama does not have the model {self.model}. Run: ollama pull {self.model}"
                )
            raise LLMUnavailable(f"Ollama could not answer: {error.error}")
        try:
            reply = schema.model_validate_json(response.message.content or "")
        except ValidationError:
            raise LLMInvalidReply("The model's reply was not in the required format.")
        return reply, response.prompt_eval_count, response.eval_count


class AnthropicProvider(Provider):
    def __init__(self) -> None:
        import anthropic

        super().__init__("anthropic", os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5"))
        self.effort = os.getenv("ANTHROPIC_EFFORT", "medium")
        self.client = anthropic.Anthropic(timeout=300)
        self.errors = anthropic
        # Without a key the SDK only fails at the first request, with a TypeError
        # the app cannot explain. Checking here gives a clear message instead.
        if not (self.client.api_key or self.client.auth_token):
            raise LLMUnavailable(
                "LLM_PROVIDER is anthropic but ANTHROPIC_API_KEY is not set in backend/.env."
            )

    def _ask(self, system, prompt, schema):
        anthropic = self.errors
        try:
            response = self.client.beta.messages.parse(
                model=self.model,
                max_tokens=16000,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_format=schema,
                output_config={"effort": self.effort},
                # If a safety check declines, the API retries on Anthropic's
                # recommended fallback model inside the same call.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
            raise LLMUnavailable("The Claude API key is missing or not valid. Check backend/.env.")
        except anthropic.NotFoundError:
            raise LLMUnavailable(f"The Claude API does not know the model {self.model}.")
        except anthropic.RateLimitError:
            raise LLMUnavailable("The Claude API rate limit was reached. Try again in a minute.")
        except anthropic.APIStatusError as error:
            raise LLMUnavailable(f"The Claude API returned an error ({error.status_code}).")
        except anthropic.APIConnectionError:
            raise LLMUnavailable("The Claude API could not be reached. Check the internet connection.")
        except ValidationError:
            # The SDK checks the reply against the schema itself, for example when it was cut off.
            raise LLMInvalidReply("The model's reply was not in the required format.")

        # A refusal has no usable content, so check before reading it.
        if response.stop_reason == "refusal":
            raise LLMRefused("The model declined to answer.")
        if response.stop_reason == "max_tokens" or response.parsed_output is None:
            raise LLMInvalidReply("The model's reply was not in the required format.")
        return response.parsed_output, response.usage.input_tokens, response.usage.output_tokens


class FakeProvider(Provider):
    """Canned answers with no LLM: always cites the first sentence of the text."""

    def __init__(self) -> None:
        super().__init__("fake", "fake")

    def _ask(self, system, prompt, schema):
        text = re.search(r"<text>\n?(.*?)\n?</text>", prompt, re.S)
        first_sentence = (text.group(1) if text else "").split(".")[0].strip()
        fields = schema.model_fields
        if "verdict" in fields:
            return schema(verdict="supported", reason="Fake LLM: always supported."), None, None
        issues = (
            [
                {
                    "criterion_id": "WCAG-3.1.3",
                    "quoted_passage": first_sentence,
                    "proposed_change": "Fake LLM: explain the medical term in plain language.",
                }
            ]
            if first_sentence
            else []
        )
        return schema(issues=issues), None, None


PROVIDERS = {"ollama": OllamaProvider, "anthropic": AnthropicProvider, "fake": FakeProvider}


def get_provider() -> Provider:
    name = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
    if name not in PROVIDERS:
        raise LLMUnavailable(f"LLM_PROVIDER must be one of {', '.join(PROVIDERS)}, not {name!r}.")
    return PROVIDERS[name]()
