# Barrier detection evaluation

Generated 2026-12-23 12:19:20 UTC. New LLM calls: 0 (the other 40 answers came from the cache).

> **No accuracy figure yet.** data/gold/labels.csv has no labels for this dataset. Only the measures that need no labels are filled in.

## How to reproduce

```bash
python scripts/evaluate.py --prompt v1 --dataset synthetic --provider anthropic --model claude-haiku-5-5 --seed 0
```

| Setting | Value |
| --- | --- |
| Model version | `claude-haiku-5-5` |
| Prompt version | v1 (sha256:7ea5d938ee5d) |
| Dataset version | synthetic-v1 (sha256:a2905061247e) |
| Gold label version | sha256:5d57d6f31410 |
| Baseline version | keywords-v1 |
| Random seed | 0 |
| Code version | 3fa3bd4 |

## Results

| Measure | LLM | Keyword baseline |
| --- | --- | --- |
| **Barrier accuracy** | n/a (no labels yet) | n/a (no labels yet) |
| Target (80%) | cannot be measured yet | cannot be measured yet |
| Ready within 48h accuracy | n/a | n/a |
| Span validity rate | 100.0% | 100.0% |
| Abstention rate | 15.0% | 22.5% |
| Total cost | $0.0078 | $0.0000 |
| Latency per note | 1.06 s mean, 2.46 s slowest | no API call |

- **Span validity**: share of all notes where the prediction passed every check, including quoting text that is really in the note. The rest count as wrong. It does not show that the quote supports the barrier: a person has to judge that.
- **Abstention**: share of all notes where the prediction was `none`.
- **Cost and latency** are from when each answer was first requested, so cached runs show the same figures.

## Rejected LLM predictions

None.

## Notes where the two methods disagree

15 of 40 notes. This does not say which one is right.

| Note | LLM | Keyword baseline |
| --- | --- | --- |
| SYN-001 | `other` | `none` |
| SYN-003 | `none` | `home_care_package` |
| SYN-006 | `transport` | `none` |
| SYN-008 | `short_term_bed` | `none` |
| SYN-010 | `home_care_package` | `none` |
| SYN-012 | `equipment_adaptation` | `home_care_package` |
| SYN-015 | `family_decision` | `care_home_bed` |
| SYN-016 | `take_home_medicines` | `home_care_package` |
| SYN-018 | `transport` | `take_home_medicines` |
| SYN-019 | `none` | `home_care_package` |
| SYN-023 | `none` | `take_home_medicines` |
| SYN-024 | `none` | `take_home_medicines` |
| SYN-031 | `family_decision` | `none` |
| SYN-034 | `other` | `none` |
| SYN-037 | `home_care_package` | `none` |
