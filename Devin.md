# Clearway — Project Context

## What we're building
Clearway is an AI discharge co-pilot for the NHS. Every day in England ~13,704
patients are medically ready to leave hospital and still in a bed, costing
~£2.7bn a year. 65% of patients delayed 7+ days are waiting for care outside
the hospital: a home-care package, a short-term/rehab bed, or a care-home bed.
The NHS only starts arranging that care once the patient is ready to leave, so
every referral starts days too late.

The NHS already has OPTICA, a free discharge tracker on the Federated Data
Platform. Independent analysis (July 2026) found no meaningful difference in
delays between trusts using it and trusts that don't. Tracking isn't fixing.
Clearway runs alongside OPTICA and acts: Understand → Act → Connect.

## What THIS repo is
This repo is the MVP for one gate only: \*\*barrier detection\*\*.

Given a free-text ward note, output:
1\. Whether the patient is likely medically ready for discharge within 48 hours
2\. Which discharge barrier applies (classification, see taxonomy below)
3\. The exact source span from the note that justifies it
4\. A confidence score

Target: correctly identify the barrier in 8 out of 10 cases, measured against
a human-labelled gold standard. **The evaluation harness matters as much as
the model** — producing a defensible, reproducible accuracy number IS the
deliverable.

Out of scope for this repo: referral drafting, transport booking, the care
provider network (Connect), FDP integration, any UI beyond a demo.

## Barrier taxonomy (fixed — do not invent categories)
\- `home_care_package`      — awaiting a package of care at home
\- `short_term_bed`         — awaiting rehab / intermediate care / step-down bed
\- `care_home_bed`          — awaiting a care-home placement
\- `take_home_medicines`    — awaiting TTO / discharge medicines
\- `transport`              — awaiting patient transport
\- `assessment`             — awaiting therapy, social work or funding assessment
\- `equipment_adaptation`   — awaiting equipment or home adaptations
\- `family_decision`        — awaiting family or patient decision
\- `other`                  — identifiable delay not above
\- `none`                   — no barrier; patient not yet medically ready, or ready to go

## Non-negotiable constraints
\- \*\*No real patient data unless explicitly cleared.\*\* Synthetic notes only
  until a credentialed dataset is approved and recorded in DATA_SOURCES.md.
  No PII in commits, logs, error messages, test fixtures or prompt caches.
\- \*\*Every prediction must cite its source span.\*\* A barrier with no quoted
  line from the note is a failed prediction, not a low-confidence one. This is
  a product requirement from our safety model: staff must be able to check it.
\- \*\*Human-in-the-loop by design.\*\* The output is a suggestion for a clinician
  to confirm. No autonomous action, no "discharge ready" verdict.
\- \*\*Reproducible evaluation.\*\* Any accuracy figure must be regenerable by
  running one command, with the model version, prompt version, dataset version
  and random seed recorded alongside the result.
\- \*\*Clinical content is owned by the human team.\*\* Our medic (CEO, Christopher
  Wong) writes the notes, the labels and the taxonomy definitions. Never
  invent, relabel or "correct" clinical content. Flag disagreements as issues.
\- \*\*Model-agnostic.\*\* Put the LLM behind an interface so we can swap providers
  and compare. Never hard-code one vendor's client into business logic.

## Team
\- Christopher Wong — CEO, medic, owns clinical content and labelling
\- Kieran Kwa — CTO, Chemistry (Imperial), reviews all code
Neither is a professional software engineer. Favour clear, readable, commented
code over clever abstraction. No exotic dependencies.

## Tech stack
Python 3.11+ · pydantic (schemas) · pytest · ruff + black ·
Streamlit (demo UI only) · pandas (evaluation) · pinned requirements.txt.
LLM access via an abstraction layer; API keys from environment variables only,
never committed. No database in the MVP.

## Repo structure
