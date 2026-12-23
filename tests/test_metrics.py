"""Checks the maths against a small example worked out by hand.

Label        Predictions
transport    transport, transport, none, failed
none         none, transport
"""

import pytest

from clearway.evaluate.metrics import (
    NoteResult,
    calculate_metrics,
    head_to_head,
    wilson_interval,
)
from clearway.models import GoldLabel, Prediction

EXAMPLE = [
    ("transport", "transport"),
    ("transport", "transport"),
    ("transport", "none"),
    ("transport", None),
    ("none", "none"),
    ("none", "transport"),
]


def make_result(note_id: str, barrier: str | None) -> NoteResult:
    if barrier is None:
        return NoteResult(note_id, None, "invalid_span")
    prediction = Prediction(
        note_id=note_id,
        ready_within_48h=True,
        barrier=barrier,
        source_span={"text": "x", "start_char": 0, "end_char": 1},
        confidence=0.5,
        model_version="m",
        prompt_version="p",
    )
    return NoteResult(note_id, prediction)


def make_gold(note_id: str, barrier: str, ready: bool = True) -> GoldLabel:
    return GoldLabel(note_id=note_id, barrier=barrier, ready_within_48h=ready, labeller_id="T")


@pytest.fixture
def results():
    return [make_result(str(i), predicted) for i, (_, predicted) in enumerate(EXAMPLE)]


@pytest.fixture
def gold():
    return {str(i): make_gold(str(i), label) for i, (label, _) in enumerate(EXAMPLE)}


def test_overall_figures(results, gold):
    metrics = calculate_metrics(results, gold)
    assert metrics.accuracy == pytest.approx(3 / 6)
    assert metrics.span_validity_rate == pytest.approx(5 / 6)
    assert metrics.abstention_rate == pytest.approx(2 / 6)
    assert metrics.readiness_accuracy == pytest.approx(5 / 6)  # The failure counts as wrong.


def test_confusion_matrix(results, gold):
    matrix = calculate_metrics(results, gold).confusion
    assert matrix.loc["transport", ["transport", "none", "failed"]].tolist() == [2, 1, 1]
    assert matrix.loc["none", ["transport", "none", "failed"]].tolist() == [1, 1, 0]
    assert matrix.to_numpy().sum() == 6


def test_per_class(results, gold):
    per_class = calculate_metrics(results, gold).per_class
    transport = per_class["transport"]
    assert transport.support == 4
    assert transport.precision == pytest.approx(2 / 3)
    assert transport.recall == pytest.approx(2 / 4)
    assert transport.f1 == pytest.approx(4 / 7)
    assert per_class["none"].precision == pytest.approx(1 / 2)
    assert per_class["assessment"].recall is None  # No examples, so not zero.


def test_unlabelled_notes_do_not_affect_accuracy(results, gold):
    del gold["3"]
    metrics = calculate_metrics(results, gold)
    assert (metrics.correct_count, metrics.labelled_count, metrics.note_count) == (3, 5, 6)


def test_no_labels_gives_no_accuracy(results):
    metrics = calculate_metrics(results, {})
    assert metrics.accuracy is None
    assert metrics.accuracy_interval is None
    assert metrics.span_validity_rate == pytest.approx(5 / 6)


def test_wilson_interval_matches_published_value():
    low, high = wilson_interval(8, 10)
    assert low == pytest.approx(0.490, abs=0.001)
    assert high == pytest.approx(0.943, abs=0.001)


def test_head_to_head(results, gold):
    baseline = [make_result(str(i), "transport") for i in range(6)]
    assert head_to_head(results, baseline, gold) == {
        "both right": 2,
        "only LLM right": 1,
        "only baseline right": 2,
        "both wrong": 1,
    }
