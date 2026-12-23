"""Note in, checked Prediction out."""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from clearway.extract.interface import LLMClient, LLMOutputError
from clearway.models import Barrier, Note, Prediction, SourceSpan, SpanMismatchError

PROMPTS_DIR = Path(__file__).parent / "prompts"

# What we ask the model to return. It gives us the quote only: LLMs are unreliable at counting
# characters, so we work out start_char and end_char ourselves in `locate_quote`.
ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "source_quote": {"type": "string"},
        "barrier": {"type": "string", "enum": [barrier.value for barrier in Barrier]},
        "ready_within_48h": {"type": "boolean"},
        "confidence": {"type": "number"},
    },
    "required": ["source_quote", "barrier", "ready_within_48h", "confidence"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Prompt:
    version: str
    system: str
    user: str
    fingerprint: str  # Changes if the wording changes, even if the version was not bumped.

    def user_message(self, note: Note) -> str:
        day = "not recorded" if note.day_of_admission is None else str(note.day_of_admission)
        # The note goes in last, so that curly brackets inside a note are left alone.
        return (
            self.user.replace("{note_type}", note.note_type)
            .replace("{day_of_admission}", day)
            .replace("{note_text}", note.text)
        )


def available_prompts() -> list[str]:
    return sorted(path.stem for path in PROMPTS_DIR.glob("*.yaml"))


def load_prompt(version: str) -> Prompt:
    if version not in available_prompts():
        raise ValueError(f"unknown prompt {version!r}; choose from {available_prompts()}")
    content = yaml.safe_load((PROMPTS_DIR / f"{version}.yaml").read_text(encoding="utf-8"))
    if content["version"] != version:
        raise ValueError(f"{version}.yaml says it is version {content['version']!r}")
    fingerprint = hashlib.sha256((content["system"] + content["user"]).encode()).hexdigest()[:12]
    return Prompt(version, content["system"], content["user"], fingerprint)


def locate_quote(note: Note, quote: str) -> SourceSpan:
    """Find the quote in the note. There is no fuzzy matching: an inexact quote raises.

    If the same text appears more than once, the first occurrence is used.
    """
    start = note.text.find(quote) if quote.strip() else -1
    if start == -1:
        raise SpanMismatchError(f"{note.note_id}: the model's quote does not appear in the note")
    return SourceSpan(text=quote, start_char=start, end_char=start + len(quote))


def parse_answer(
    note: Note, answer: dict[str, Any], model_version: str, prompt_version: str
) -> Prediction:
    """Turn the model's raw answer into a Prediction, or raise if it breaks a rule."""
    if set(answer) != set(ANSWER_SCHEMA["required"]):
        raise LLMOutputError(f"{note.note_id}: model returned missing or unexpected fields")
    if not isinstance(answer["source_quote"], str):
        raise LLMOutputError(f"{note.note_id}: source_quote is not text")
    span = locate_quote(note, answer["source_quote"])
    try:
        prediction = Prediction(
            note_id=note.note_id,
            ready_within_48h=answer["ready_within_48h"],
            barrier=answer["barrier"],
            source_span=span,
            confidence=answer["confidence"],
            model_version=model_version,
            prompt_version=prompt_version,
        )
    except ValidationError as error:
        fields = ", ".join(str(problem["loc"][0]) for problem in error.errors())
        raise LLMOutputError(f"{note.note_id}: model gave an invalid {fields}") from None
    return prediction.verify_against(note)


def predict(note: Note, client: LLMClient, prompt: Prompt) -> Prediction:
    """Run one note through the LLM. Used by the demo; the evaluation adds caching."""
    answer = client.complete(prompt.system, prompt.user_message(note), ANSWER_SCHEMA)
    return parse_answer(note, answer, client.model_version, prompt.version)
