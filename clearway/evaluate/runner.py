"""Run the LLM and the keyword baseline over a dataset.

Each LLM answer is saved in cache/, and later runs reuse it. This matters because an LLM can
answer the same question differently each time: the cache is what makes a reported figure
repeatable. The cache is committed to git so that anyone can regenerate the figures, even
without an API key. It only ever holds answers about synthetic notes.
"""

import hashlib
import json
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from clearway.baseline import predict_baseline
from clearway.data import REPO_ROOT
from clearway.evaluate.metrics import NoteResult
from clearway.extract.interface import LLMClient, LLMOutputError, Usage
from clearway.extract.pipeline import ANSWER_SCHEMA, Prompt, parse_answer
from clearway.models import Note, SpanMismatchError

CACHE_DIR = REPO_ROOT / "cache"


def cache_path(note: Note, model: str, prompt: Prompt, seed: int, cache_dir: Path) -> Path:
    """Where this answer is stored. Changing anything that could alter it gives a new path."""
    ingredients = json.dumps(
        [model, prompt.system, prompt.user_message(note), ANSWER_SCHEMA, seed], sort_keys=True
    )
    key = hashlib.sha256(ingredients.encode()).hexdigest()[:16]
    return cache_dir / model / prompt.version / f"{note.note_id}-{key}.json"


def ask_llm(note: Note, client: LLMClient, prompt: Prompt) -> dict[str, Any]:
    """Call the LLM once and record its answer, cost and latency.

    Network and API errors are not caught. They stop the run, because an outage should not be
    scored as a wrong answer. Finished notes are cached, so a rerun carries on from there.
    """
    started = time.perf_counter()
    try:
        answer = client.complete(prompt.system, prompt.user_message(note), ANSWER_SCHEMA)
    except LLMOutputError:
        answer = None  # The model replied with something unusable. That is scored as wrong.
    latency = round(time.perf_counter() - started, 3)
    return {"answer": answer, "usage": asdict(client.last_usage), "latency_s": latency}


def run_llm(
    notes: list[Note],
    client: LLMClient,
    prompt: Prompt,
    seed: int,
    cache_dir: Path = CACHE_DIR,
) -> tuple[list[NoteResult], int]:
    """Return one result per note, and how many new LLM calls were made."""
    results = []
    new_calls = 0
    for note in notes:
        if not note.is_synthetic:
            raise PermissionError(f"{note.note_id} is not synthetic, so it cannot be used yet")

        path = cache_path(note, client.model_version, prompt, seed, cache_dir)
        if path.exists():
            record = json.loads(path.read_text(encoding="utf-8"))
        else:
            record = ask_llm(note, client, prompt)
            new_calls += 1
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

        # Cached answers go through the same checks as new ones.
        prediction, failure = None, None
        try:
            if record["answer"] is None:
                raise LLMOutputError(f"{note.note_id}: unusable model output")
            prediction = parse_answer(note, record["answer"], client.model_version, prompt.version)
        except SpanMismatchError:
            failure = "invalid_span"
        except LLMOutputError:
            failure = "invalid_output"
        results.append(
            NoteResult(
                note.note_id, prediction, failure, Usage(**record["usage"]), record["latency_s"]
            )
        )
    return results, new_calls


def run_baseline(notes: list[Note]) -> list[NoteResult]:
    return [
        NoteResult(note.note_id, predict_baseline(note), usage=Usage(cost_usd=0.0))
        for note in notes
    ]


class CachedOnlyClient:
    """Stands in for the real client when there is no API key, so cached results still work."""

    def __init__(self, model_version: str, reason: str):
        self.model_version = model_version
        self.last_usage = Usage()
        self._reason = reason

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError(f"No cached answer for this note, and no LLM available. {self._reason}")
