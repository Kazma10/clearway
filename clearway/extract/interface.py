"""The only file that knows about specific LLM providers.

Everything else uses the `LLMClient` interface. To add a provider, write a class with the same
attributes and `complete` method, then add it to `build_client` at the bottom.
"""

import json
import os
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class Usage:
    """Tokens used by one call, and its cost if we know the price."""

    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float | None = None


class LLMOutputError(ValueError):
    """The model replied, but not with a usable JSON object."""


class LLMClient(Protocol):
    model_version: str
    last_usage: Usage  # Updated by every call to complete().

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        """Send one request and return JSON matching `schema`."""
        ...


class AnthropicClient:
    """Claude, using the API key in the ANTHROPIC_API_KEY environment variable."""

    DEFAULT_MODEL = "claude-haiku-5-5"  # The cheapest current model

    # US dollars per million tokens (input, output).
    # Source: https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-12-23)
    PRICES = {
        "claude-haiku-5-5": (0.10, 0.50),
        "claude-haiku-4-5-20251001": (1.00, 5.00),
        "claude-sonnet-5-6": (2.00, 10.00),
        "claude-opus-5-6": (4.00, 20.00),
    }

    def __init__(self, model: str | None = None):
        # Imported here so the rest of Clearway runs without this provider installed.
        import anthropic

        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("Set the ANTHROPIC_API_KEY environment variable to use the LLM.")
        self.model_version = model or self.DEFAULT_MODEL
        self.last_usage = Usage()
        self._client = anthropic.Anthropic(api_key=api_key, max_retries=4, timeout=60)

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        response = self._client.messages.create(
            model=self.model_version,
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"format": {"type": "json_schema", "schema": schema}},
        )
        self.last_usage = self._usage(response.usage.input_tokens, response.usage.output_tokens)

        text = "".join(block.text for block in response.content if block.type == "text")
        try:
            answer = json.loads(text)
        except json.JSONDecodeError:
            # `from None` drops the original error, which would contain the model's text.
            raise LLMOutputError(
                f"model did not return valid JSON (stop reason: {response.stop_reason})"
            ) from None
        if not isinstance(answer, dict):
            raise LLMOutputError("model returned JSON that is not an object")
        return answer

    def _usage(self, input_tokens: int, output_tokens: int) -> Usage:
        price = self.PRICES.get(self.model_version)
        cost = None
        if price:
            cost = (input_tokens * price[0] + output_tokens * price[1]) / 1_000_000
        return Usage(input_tokens, output_tokens, cost)


class FakeLLMClient:
    """Returns canned answers in order. Used in tests so they never touch the network."""

    def __init__(self, responses: list[dict[str, Any]], model_version: str = "fake-llm"):
        self.model_version = model_version
        self.last_usage = Usage()
        self.calls: list[dict[str, Any]] = []  # What we were asked, so tests can check it.
        self._responses = list(responses)

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        self.calls.append({"system": system, "user": user, "schema": schema})
        if not self._responses:
            raise AssertionError("FakeLLMClient has run out of canned responses")
        self.last_usage = Usage(input_tokens=100, output_tokens=20, cost_usd=0.001)
        return self._responses.pop(0)


def build_client(provider: str = "anthropic", model: str | None = None) -> LLMClient:
    """Create a client by name. This is the one place to register a new provider."""
    if provider == "anthropic":
        return AnthropicClient(model)
    raise ValueError(f"unknown LLM provider: {provider}")
