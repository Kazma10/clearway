"""The whole pipeline, end to end, using FakeLLMClient. Nothing here uses the network."""

from datetime import UTC, datetime

import pytest

from clearway.data import REPO_ROOT
from clearway.evaluate.report import RunInfo, build_report
from clearway.evaluate.runner import run_baseline, run_llm
from clearway.extract.interface import FakeLLMClient, LLMOutputError
from clearway.extract.pipeline import load_prompt, predict
from clearway.models import Barrier, GoldLabel, SpanMismatchError

PROMPT = load_prompt("v1")


def report_for(llm, baseline, gold, new_calls=0) -> str:
    info = RunInfo("cmd", "fake-llm", "v1", "d", "g", "b", 0, "c", new_calls)
    return build_report(info, llm, baseline, gold, now=datetime(2026, 1, 1, tzinfo=UTC))


def test_predict_returns_a_checked_prediction(note, good_answer):
    client = FakeLLMClient([good_answer])
    prediction = predict(note, client, PROMPT)
    assert prediction.barrier is Barrier.HOME_CARE_PACKAGE
    span = prediction.source_span
    assert note.text[span.start_char : span.end_char] == good_answer["source_quote"]
    assert (prediction.model_version, prediction.prompt_version) == ("fake-llm", "v1")
    assert note.text in client.calls[0]["user"]


@pytest.mark.parametrize("quote", ["awaiting transport", "plan: awaiting poc", "", "  "])
def test_invented_quote_raises(note, good_answer, quote):
    with pytest.raises(SpanMismatchError):
        predict(note, FakeLLMClient([good_answer | {"source_quote": quote}]), PROMPT)


@pytest.mark.parametrize(
    "change", [{"barrier": "housing"}, {"confidence": 7}, {"extra": 1}, {"source_quote": None}]
)
def test_unusable_answer_raises(note, good_answer, change):
    with pytest.raises(LLMOutputError):
        predict(note, FakeLLMClient([good_answer | change]), PROMPT)


def test_prompt_uses_the_taxonomy_word_for_word():
    """The definitions in Devin.md and in the prompt must be identical."""
    taxonomy = (REPO_ROOT / "Devin.md").read_text(encoding="utf-8")
    taxonomy = taxonomy.split("## Barrier taxonomy")[1].split("## Non-negotiable")[0]
    lines = [line for line in taxonomy.splitlines() if "`" in line]
    assert len(lines) == len(Barrier)
    for line in lines:
        name = line.split("`")[1]
        definition = line.split("—", 1)[1].strip()
        assert f"- {name}: {definition}\n" in PROMPT.system


def test_second_run_uses_the_cache_and_gives_the_same_report(note, good_answer, tmp_path):
    gold = {
        note.note_id: GoldLabel(
            note_id=note.note_id,
            barrier="home_care_package",
            ready_within_48h=True,
            labeller_id="T",
        )
    }
    baseline = run_baseline([note])
    first, first_calls = run_llm([note], FakeLLMClient([good_answer]), PROMPT, 0, tmp_path)
    # This client has no answers, so it would raise if it were called.
    second, second_calls = run_llm([note], FakeLLMClient([]), PROMPT, 0, tmp_path)

    assert (first_calls, second_calls) == (1, 0)
    assert first == second
    report = report_for(second, baseline, gold)
    assert report == report_for(first, baseline, gold)
    assert "100.0% (1/1" in report
    assert note.text not in report


def test_new_seed_asks_again(note, good_answer, tmp_path):
    run_llm([note], FakeLLMClient([good_answer]), PROMPT, 0, tmp_path)
    _, new_calls = run_llm([note], FakeLLMClient([good_answer]), PROMPT, 1, tmp_path)
    assert new_calls == 1


def test_invented_quote_is_scored_as_a_failure(note, good_answer, tmp_path):
    bad = good_answer | {"source_quote": "not in the note"}
    results, _ = run_llm([note], FakeLLMClient([bad]), PROMPT, 0, tmp_path)
    assert results[0].prediction is None
    assert results[0].failure == "invalid_span"


def test_report_without_labels_gives_no_accuracy(note, good_answer, tmp_path):
    results, _ = run_llm([note], FakeLLMClient([good_answer]), PROMPT, 0, tmp_path)
    report = report_for(results, run_baseline([note]), gold={})
    assert "No accuracy figure yet" in report
    assert "cannot be measured yet" in report


def test_real_notes_are_refused(note, tmp_path):
    real = note.model_copy(update={"is_synthetic": False})
    with pytest.raises(PermissionError):
        run_llm([real], FakeLLMClient([]), PROMPT, 0, tmp_path)
