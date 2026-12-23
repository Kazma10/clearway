"""Write the evaluation as a markdown report. Reports never contain note text."""

from dataclasses import dataclass
from datetime import UTC, datetime

from clearway.evaluate.metrics import FAILED, Metrics, NoteResult, calculate_metrics, head_to_head
from clearway.models import GoldLabel

TARGET_ACCURACY = 0.8  # From Devin.md: 8 out of 10 cases.


@dataclass(frozen=True)
class RunInfo:
    """Everything needed to reproduce a run."""

    command: str
    model_version: str
    prompt_version: str
    dataset_version: str
    gold_version: str
    baseline_version: str
    seed: int
    code_version: str
    new_llm_calls: int


def percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def number(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def table(header: list[str], rows: list[list[object]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(str(cell) for cell in line) + " |" for line in lines)


def accuracy_text(metrics: Metrics) -> str:
    if metrics.accuracy is None:
        return "n/a (no labels yet)"
    low, high = metrics.accuracy_interval
    return (
        f"{metrics.accuracy:.1%} ({metrics.correct_count}/{metrics.labelled_count}; "
        f"95% CI {low:.0%} to {high:.0%})"
    )


def target_text(metrics: Metrics) -> str:
    if metrics.accuracy is None:
        return "cannot be measured yet"
    return "met" if metrics.accuracy >= TARGET_ACCURACY else "not met"


def cost_text(results: list[NoteResult]) -> str:
    costs = [result.usage.cost_usd for result in results]
    if any(cost is None for cost in costs):
        return "unknown (no price listed for this model)"
    return f"${sum(costs):.4f}"


def latency_text(results: list[NoteResult]) -> str:
    times = [result.latency_s for result in results if result.latency_s is not None]
    if not times:
        return "no API call"
    return f"{sum(times) / len(times):.2f} s mean, {max(times):.2f} s slowest"


def class_section(title: str, metrics: Metrics) -> str:
    rows = [
        [f"`{name}`", item.support, percent(item.precision), percent(item.recall), number(item.f1)]
        for name, item in metrics.per_class.items()
    ]
    # The matrix is wide, so its columns are numbered in the same order as its rows.
    names = list(metrics.confusion.index)
    header = ["Human label", *[str(i) for i in range(1, len(names) + 1)], FAILED]
    matrix = [
        [f"{i}. `{name}`", *metrics.confusion.loc[name].tolist()]
        for i, name in enumerate(names, start=1)
    ]
    return "\n\n".join(
        [
            f"## {title}: by category",
            table(["Category", "Labelled notes", "Precision", "Recall", "F1"], rows),
            f"### {title}: confusion matrix",
            "Rows are the human label. Columns are the prediction, numbered as in the rows.",
            table(header, matrix),
        ]
    )


def build_report(
    info: RunInfo,
    llm: list[NoteResult],
    baseline: list[NoteResult],
    gold: dict[str, GoldLabel],
    now: datetime | None = None,
) -> str:
    now = now or datetime.now(UTC)
    llm_metrics = calculate_metrics(llm, gold)
    baseline_metrics = calculate_metrics(baseline, gold)
    labelled, total = llm_metrics.labelled_count, llm_metrics.note_count

    parts = [
        "# Barrier detection evaluation",
        f"Generated {now:%Y-%m-%d %H:%M:%S} UTC. New LLM calls: {info.new_llm_calls} "
        f"(the other {total - info.new_llm_calls} answers came from the cache).",
    ]
    if labelled == 0:
        parts.append(
            "> **No accuracy figure yet.** data/gold/labels.csv has no labels for this dataset. "
            "Only the measures that need no labels are filled in."
        )
    elif labelled < total:
        parts.append(
            f"> **Partly labelled.** Accuracy covers {labelled} of {total} notes, so it may change."
        )

    parts += [
        "## How to reproduce",
        f"```bash\n{info.command}\n```",
        table(
            ["Setting", "Value"],
            [
                ["Model version", f"`{info.model_version}`"],
                ["Prompt version", info.prompt_version],
                ["Dataset version", info.dataset_version],
                ["Gold label version", info.gold_version],
                ["Baseline version", info.baseline_version],
                ["Random seed", info.seed],
                ["Code version", info.code_version],
            ],
        ),
        "## Results",
        table(
            ["Measure", "LLM", "Keyword baseline"],
            [
                [
                    "**Barrier accuracy**",
                    accuracy_text(llm_metrics),
                    accuracy_text(baseline_metrics),
                ],
                [
                    f"Target ({TARGET_ACCURACY:.0%})",
                    target_text(llm_metrics),
                    target_text(baseline_metrics),
                ],
                [
                    "Ready within 48h accuracy",
                    percent(llm_metrics.readiness_accuracy),
                    percent(baseline_metrics.readiness_accuracy),
                ],
                [
                    "Span validity rate",
                    percent(llm_metrics.span_validity_rate),
                    percent(baseline_metrics.span_validity_rate),
                ],
                [
                    "Abstention rate",
                    percent(llm_metrics.abstention_rate),
                    percent(baseline_metrics.abstention_rate),
                ],
                ["Total cost", cost_text(llm), cost_text(baseline)],
                ["Latency per note", latency_text(llm), latency_text(baseline)],
            ],
        ),
        "- **Span validity**: share of all notes where the prediction passed every check, "
        "including quoting text that is really in the note. The rest count as wrong. It does not "
        "show that the quote supports the barrier: a person has to judge that.\n"
        "- **Abstention**: share of all notes where the prediction was `none`.\n"
        "- **Cost and latency** are from when each answer was first requested, "
        "so cached runs show the same figures.",
    ]

    if labelled:
        counts = head_to_head(llm, baseline, gold)
        parts += [
            "## Does the LLM beat keywords?",
            table(["Outcome", "Notes"], [[name, count] for name, count in counts.items()]),
            class_section("LLM", llm_metrics),
            class_section("Keyword baseline", baseline_metrics),
        ]

    failures = [[result.note_id, result.failure] for result in llm if result.failure]
    parts.append("## Rejected LLM predictions")
    parts.append(table(["Note", "Reason"], failures) if failures else "None.")

    baseline_by_id = {result.note_id: result for result in baseline}
    disagreements = [
        [result.note_id, f"`{result.barrier}`", f"`{baseline_by_id[result.note_id].barrier}`"]
        for result in llm
        if result.barrier != baseline_by_id[result.note_id].barrier
    ]
    parts.append("## Notes where the two methods disagree")
    parts.append(f"{len(disagreements)} of {total} notes. This does not say which one is right.")
    if disagreements:
        parts.append(table(["Note", "LLM", "Keyword baseline"], disagreements))
    return "\n\n".join(parts) + "\n"
