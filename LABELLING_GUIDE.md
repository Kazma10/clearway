# Labelling guide

For Christopher. This is a draft structure: every **TODO** is a clinical decision for you to make.
Please settle the TODOs before you start, so that the same rule applies to all 40 notes.

## How to label

1. Read `data/synthetic/notes_to_label.md`. Label before looking at `scripts/generate_notes.py`,
   `reports/`, `cache/` or the pull request's list of assumptions, as they could sway you.
2. Fill in one row per note in `data/gold/labels.csv`:

| Column | What to enter |
| --- | --- |
| `barrier` | One category name from below, spelt exactly |
| `ready_within_48h` | `true` or `false`: is the patient likely to be medically ready within 48 hours? Judge medical readiness only, not whether they can actually leave |
| `labeller_id` | Your initials, for example `CW` |
| `notes` | Optional: a second barrier, or why it was a hard call |

3. Use only what the note says. If you cannot decide, leave the whole row blank and tell Kieran.
   Blank rows are left out of the accuracy figure. Half-filled rows cause an error.

## Categories

Definitions in *italics* are copied from `Devin.md`.

**`home_care_package`**: *awaiting a package of care at home.* Include notes where this is what the
patient is waiting for. Exclude waits that fit another definition better.
TODO: does restarting an existing package count? If a package is agreed but has no start date, is
that still a barrier?

**`short_term_bed`**: *awaiting rehab / intermediate care / step-down bed.* Include waits for a
temporary bed outside this hospital. Exclude long-term care-home places.
TODO: where does a temporary bed inside a care home go? Does a transfer to another acute hospital
count here or as `other`?

**`care_home_bed`**: *awaiting a care-home placement.* Include residential and nursing homes.
Exclude waits where the family is still choosing, if you decide those are `family_decision`.
TODO: does a delayed return to the patient's existing care home count?

**`take_home_medicines`**: *awaiting TTO / discharge medicines.* Include medicines holding up the
patient's departure. Exclude medicines already given to the patient.
TODO: does a TTO that has not been written yet count, or only one waiting on pharmacy? What about
IV antibiotics at home?

**`transport`**: *awaiting patient transport.* Include hospital-arranged transport. Exclude
transport that is booked and on time.
TODO: does waiting for a relative to collect the patient count?

**`assessment`**: *awaiting therapy, social work or funding assessment.* Include assessments that
must happen before discharge. Exclude assessments that are finished and have led to another wait.
TODO: does an assessment by a care home count here or as `care_home_bed`? What about medical
reviews and scans?

**`equipment_adaptation`**: *awaiting equipment or home adaptations.* Include items or work needed
before the patient can go home. Exclude equipment already in place.
TODO: does a key safe count? What about home oxygen?

**`family_decision`**: *awaiting family or patient decision.* Include waits for the patient or
family to choose or agree. Exclude family who have only been informed.
TODO: does a best-interests or mental capacity process count here or as `assessment`?

**`other`**: *identifiable delay not above.* Include a clear delay that fits nothing else, and say
what it is in `notes`. Exclude vague notes with no identifiable delay.
TODO: list the common ones you expect, such as housing or safeguarding.

**`none`**: *no barrier; patient not yet medically ready, or ready to go.* Include both kinds.
TODO: if a patient is not medically ready but a future barrier is mentioned, is it `none`?

## Difficult notes

- **More than one barrier:** enter one category in `barrier` and the others in `notes`.
  TODO: choose the rule for which comes first. Options: the one that will take longest, the one
  the note stresses most, or the one that must be solved first. The prompt currently uses "the one
  the note presents as the main thing holding up discharge", so tell Kieran if you choose another.
- **Mentioned but resolved:** TODO: confirm that a resolved barrier is ignored. The prompt
  currently assumes so.
- **Implied, not stated:** TODO: decide how strong the hint must be before you label a barrier
  instead of `none`.
