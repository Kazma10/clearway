"""The maths behind the evaluation report.

Two rules keep the numbers honest:
- A failed prediction (for example, an invented quote) counts as wrong. It is never dropped.
- A figure that cannot be calculated is None and is shown as "n/a", never as 0.
"""

from dataclasses import dataclass, field
from math import sqrt

import pandas as pd

from clearway.extract.interface import Usage
from clearway.models import Barrier, GoldLabel, Prediction

FAILED = "failed"  # Extra column in the confusion matrix for rejected predictions.


@dataclass(frozen=True)
class NoteResult:
    """What happened to one note: a valid prediction, or the reason it was rejected."""

    note_id: str
    prediction: Prediction | None
    failure: str | None = None  # "invalid_span" or "invalid_output"
    usage: Usage = field(default_factory=Usage)
    latency_s: float | None = None

    @property
    def barrier(self) -> str:
        return self.prediction.barrier.value if self.prediction else FAILED


@dataclass(frozen=True)
class ClassMetrics:
    support: int  # How many gold labels have this category.
    precision: float | None
    recall: float | None
    f1: float | None


@dataclass(frozen=True)
class Metrics:
    # These need no labels.
    note_count: int
    span_validity_rate: float | None
    abstention_rate: float | None
    # These use labelled notes only, and are None until there are some.
    labelled_count: int
    correct_count: int
    accuracy: float | None
    accuracy_interval: tuple[float, float] | None
    readiness_accuracy: float | None
    per_class: dict[str, ClassMetrics]
    confusion: pd.DataFrame


def divide(top: float, bottom: float) -> float | None:
    return top / bottom if bottom else None


def wilson_interval(correct: int, total: int) -> tuple[float, float] | None:
    """95% confidence interval for a proportion. It is wide when there are few notes."""
    if total == 0:
        return None
    z = 1.96
    p = correct / total
    centre = p + z**2 / (2 * total)
    margin = z * sqrt(p * (1 - p) / total + z**2 / (4 * total**2))
    scale = 1 + z**2 / total
    return max(0.0, (centre - margin) / scale), min(1.0, (centre + margin) / scale)


def confusion_matrix(pairs: list[tuple[str, str]]) -> pd.DataFrame:
    """Rows are the human label, columns are the prediction. `pairs` is (label, prediction)."""
    categories = [barrier.value for barrier in Barrier]
    matrix = pd.DataFrame(0, index=categories, columns=[*categories, FAILED])
    for gold, predicted in pairs:
        matrix.loc[gold, predicted] += 1
    return matrix


def class_metrics(matrix: pd.DataFrame) -> dict[str, ClassMetrics]:
    """Precision, recall and F1 for each category, from the confusion matrix."""
    results = {}
    for name in matrix.index:
        true_positives = int(matrix.loc[name, name])
        support = int(matrix.loc[name].sum())
        predicted = int(matrix[name].sum())
        results[name] = ClassMetrics(
            support=support,
            # Precision: when we said this category, how often were we right?
            precision=divide(true_positives, predicted),
            # Recall: of the notes that really are this category, how many did we find?
            recall=divide(true_positives, support),
            f1=divide(2 * true_positives, predicted + support),
        )
    return results


def calculate_metrics(results: list[NoteResult], gold: dict[str, GoldLabel]) -> Metrics:
    predictions = [result.prediction for result in results if result.prediction]
    # Only predictions with a verified quote exist, so any other failure also lacks a valid span.
    abstained = [item for item in predictions if item.barrier is Barrier.NONE]

    labelled = [result for result in results if result.note_id in gold]
    pairs = [(gold[result.note_id].barrier.value, result.barrier) for result in labelled]
    correct = sum(truth == predicted for truth, predicted in pairs)
    readiness_correct = sum(
        result.prediction is not None
        and result.prediction.ready_within_48h == gold[result.note_id].ready_within_48h
        for result in labelled
    )
    matrix = confusion_matrix(pairs)

    return Metrics(
        note_count=len(results),
        span_validity_rate=divide(len(predictions), len(results)),
        abstention_rate=divide(len(abstained), len(results)),
        labelled_count=len(labelled),
        correct_count=correct,
        accuracy=divide(correct, len(labelled)),
        accuracy_interval=wilson_interval(correct, len(labelled)),
        readiness_accuracy=divide(readiness_correct, len(labelled)),
        per_class=class_metrics(matrix),
        confusion=matrix,
    )


def head_to_head(
    llm: list[NoteResult], baseline: list[NoteResult], gold: dict[str, GoldLabel]
) -> dict[str, int]:
    """Count, over labelled notes, which method got the barrier right."""
    baseline_by_id = {result.note_id: result for result in baseline}
    counts = {"both right": 0, "only LLM right": 0, "only baseline right": 0, "both wrong": 0}
    for result in llm:
        if result.note_id not in gold:
            continue
        truth = gold[result.note_id].barrier.value
        llm_right = result.barrier == truth
        baseline_right = baseline_by_id[result.note_id].barrier == truth
        if llm_right and baseline_right:
            counts["both right"] += 1
        elif llm_right:
            counts["only LLM right"] += 1
        elif baseline_right:
            counts["only baseline right"] += 1
        else:
            counts["both wrong"] += 1
    return counts
