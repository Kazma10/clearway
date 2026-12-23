# Clearway: barrier detection

Reads a free-text ward note and suggests what is holding up the patient's discharge, quoting the
line that supports it. Each result is a suggestion for a clinician to confirm.

Read [Devin.md](Devin.md) first: it has the project context and the rules we do not break.

> **Synthetic notes only.** Do not put real patient data in this repo or in the demo.

## Setup

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...       # Windows: set ANTHROPIC_API_KEY=...
```

The key is needed only for new LLM calls. The tests, the keyword baseline and evaluations that are
already cached all work without it.

## Run the demo

```bash
streamlit run app.py
```

## Evaluate

```bash
python scripts/evaluate.py --prompt v1 --dataset synthetic
```

This runs the LLM and the keyword baseline side by side, compares both with the human labels in
`data/gold/labels.csv`, and writes a report to `reports/`. There is no accuracy figure until that
file has labels in it. Follow [LABELLING_GUIDE.md](LABELLING_GUIDE.md) to add them.

**Reproducibility.** LLM answers are saved in `cache/`, so the same command gives the same numbers
each time. Commit `cache/` together with the report it supports. The LLM provider we use has no
random seed setting, so `--seed 1` means "ask again and keep a separate set of answers". Use it to
see how much the results vary between runs.

**Compare models or prompts.** Use `--model claude-sonnet-5-6`, or copy `v1.yaml` to `v2.yaml`,
change its `version`, and use `--prompt v2`.

## Check the code

```bash
pytest
ruff check . && black --check .
```

## Regenerate the synthetic notes

```bash
python scripts/generate_notes.py
```

The same seed gives the same notes. An existing `labels.csv` is never overwritten. If you change
the notes, raise `DATASET_VERSION` in the script and have the changed notes labelled again.

## Where things are

```text
Devin.md                 Project context and rules
LABELLING_GUIDE.md       How to label notes
DATA_SOURCES.md          Which datasets are approved
app.py                   Demo page
.streamlit/config.toml   Demo page colours and font
demo.css                 Demo page styles
static/                  The demo page's font and its licence
clearway/
  models.py              Data shapes, and the check that every quote is real
  data.py                Loads notes and labels
  baseline.py            Keyword baseline
  extract/
    interface.py         LLM providers (the only file that knows about them)
    pipeline.py          Note in, checked prediction out
    prompts/v1.yaml      The prompt
  evaluate/
    metrics.py           The maths
    runner.py            Runs both methods, with caching
    report.py            Writes the report
scripts/
  generate_notes.py      Writes the synthetic notes (labellers: do not read)
  evaluate.py            Runs an evaluation
data/                    synthetic/ has the notes, gold/ has the human labels
cache/                   Saved LLM answers
reports/                 Evaluation reports
tests/
```
