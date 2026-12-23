"""Write 40 invented ward notes to data/synthetic/, and an empty label sheet to data/gold/.

    python scripts/generate_notes.py

CHRISTOPHER: please do not read this file until you have finished labelling. It shows what each
note was written to test, which could sway your labels. Read this instead, which has no hints:
data/synthetic/notes_to_label.md

Everything here is made up. No note is based on a real patient or a real record.

- The headings below ("home_care_package" and so on) are only what the author was aiming for.
  They are NOT gold labels, and they are never written to disk or used in the evaluation.
- Notes are shuffled before they get an ID, so the ID gives nothing away.
- The same seed always gives exactly the same notes.
- An existing labels.csv is never overwritten.
"""

import argparse
import csv
import json
import random
from pathlib import Path

from clearway.data import DATA_DIR, GOLD_COLUMNS, GOLD_PATH, load_gold, load_notes
from clearway.models import Note

DATASET_VERSION = "synthetic-v1"
DEFAULT_SEED = 2026

SURNAMES = (
    "Abbotsley Barrowden Coldwick Dunmarsh Elverton Fenwray Garsdale Hexwood Inglemoor Jarrowby "
    "Kelbrook Larkhurst Marwick Netherby Oakenfell Penhallow Quarmley Ravensby Selwick Tarnbrook "
    "Ulverby Venmoor Wetherden Yarrowby Ashcombley Birkenshaw Cawthwaite Drayford Eskmoor "
    "Farndale Grizewood Hollinby Ivesdale Kirkmoor Lindenby Mossgrave Norbrook Ormsdale "
    "Pickersby Rushmere"
).split()
CONSULTANTS = ["Dr Thornley", "Dr Okonveld", "Dr Pemridge", "Dr Rashdale", "Dr Winterby"]

# Each entry is (note type, day of admission or None, text).
# {mr}, {mrs}, {age}, {bed} and {cons} are filled in with invented values.
WARD, NURSING, SUMMARY = "ward_round", "nursing", "discharge_summary"

NOTES: dict[str, list[tuple[str, int | None, str]]] = {
    "home_care_package": [
        (
            WARD,
            9,
            """WR {cons}
{mrs} {age}F Bed {bed}
Adm w CAP. Completed PO abx. Obs stable, NEWS 0, sats 95% RA.
E+D well. Mob w ZF + SV.
Imp: resolved CAP, MFFD
Plan:
- awaiting POC QDS, ref w brokerage, no start date yet
- cont reg meds""",
        ),
        (
            NURSING,
            14,
            """Nursing note - late shift
{mr}, {age}M, bed {bed}. Settled pm. Obs stable. BO x1.
A of 1 for w+d, needs prompting w meds.
MFFD since Fri. D/C coordinator rang - care agency can't pick up the double-up calls until next wk, still looking for another provider.
Pt fed up of waiting, reassured.""",
        ),
        (
            SUMMARY,
            11,
            """DRAFT D/C SUMMARY - not yet sent
{mrs} {age}F
Dx: UTI + delirium, now resolved. 4AT 0.
Baseline: lives alone, indep prior to adm.
Function now: A of 1 transfers, needs help w personal care + meals.
Progress: medically optimised.
D/C delayed: new package of care requested TDS, awaiting start date from local authority.""",
        ),
    ],
    "short_term_bed": [
        (
            WARD,
            12,
            """Ortho-geris WR {cons}
{mrs} {age}F Bed {bed}
D10 post L hemi for #NOF. Wound dry, clips out. Hb 98 stable. Pain controlled.
PT: A of 2 w WZF, 5m. Good rehab potential.
MFFD
Plan: P2 bed requested, on w/l for community rehab. No bed today.""",
        ),
        (
            NURSING,
            17,
            """{mr} {age}M bed {bed}
Obs stable. Eating + drinking. SSKIN done, areas intact.
Transfers A of 1 w stedy. Did well w physio this am.
Medically fit. Accepted by intermediate care unit but no beds til at least Thurs.
Pt + wife aware.""",
        ),
        (
            WARD,
            21,
            """Stroke WR {cons}
{mr} {age}M
R MCA infarct, D21. Neuro stable. Swallow - L4 diet, normal fluids. BP 132/74.
Mild L sided weakness, working w PT/OT daily.
Medically stable for transfer.
Plan
1. awaiting step-down bed for ongoing rehab, ref accepted
2. cont clopidogrel + statin""",
        ),
    ],
    "care_home_bed": [
        (
            WARD,
            26,
            """WR {cons} Bed {bed}
{mrs} {age}F. Adv dementia, adm w asp pneumonia, treated.
Obs stable off abx 5/7. Eating small amounts, SLT plan in place.
MFFD.
Best interests mtg held - for NH. Funding agreed.
Plan: awaiting nursing home placement, 2 homes declined, ref sent to further 3.""",
        ),
        (
            NURSING,
            19,
            """Night report. {mr} {age}M bed {bed}
Slept well. Pad changed x2. Obs stable. No concerns o/n.
MFFD. Residential home has assessed and accepted him, waiting for room to become free, ?early next week.
Son updated yest.""",
        ),
        (
            SUMMARY,
            30,
            """DRAFT discharge summary (pt remains inpt)
{mrs} {age}F
Adm: recurrent falls, long lie, rhabdo - resolved, CK normal, U+E back to baseline.
Unable to return to own home, agreed by pt, family and MDT.
Medically optimised for d/c.
Outstanding: care home vacancy. All paperwork complete. SW searching for suitable home.""",
        ),
    ],
    "take_home_medicines": [
        (
            NURSING,
            4,
            """{mr} {age}M bed {bed}
Seen on WR - home today. Cannula out. Obs stable.
Wife here to collect, bags packed.
TTOs not back from pharmacy, chased x2. Told another 2-3 hrs.""",
        ),
        (
            WARD,
            6,
            """WR {cons}
{mrs} {age}F Bed {bed}
IECOPD. Back to baseline, sats 90% RA (target 88-92). Walking to toilet.
Fit for d/c today.
Home w existing support, dtr collecting.
- TTO needs writing - pred 5/7 + inhalers. Can't go until done
- resp nurse f/u 6/52""",
        ),
        (
            NURSING,
            8,
            """Late entry. {mrs}, {age}F, bed {bed}
MFFD this am. Own POC restarts tonight, confirmed.
D/C held - new dosette box needed as meds changed (apixaban started, amlodipine stopped). Pharmacy say ready tomorrow am.
Pt + son informed.""",
        ),
    ],
    "transport": [
        (
            NURSING,
            7,
            """{mrs} {age}F bed {bed}
For d/c home today. TTOs given + explained. Letter done. POC in place from tonight.
Hosp transport booked 10am, not arrived by 17:30. PTS say no crew available today. Rebooked tomorrow.
Pt stays overnight. Care agency informed.""",
        ),
        (
            WARD,
            13,
            """WR {cons}
{mr} {age}M Bed {bed}
Cellulitis, much improved. Obs stable. PO fluclox to complete.
MFFD, returning to own nursing home, home happy to have him back.
Everything ready. Needs bariatric stretcher ambulance - earliest slot Weds.
Plan: await transport.""",
        ),
        (
            NURSING,
            None,
            """D/C lounge handover
{mr} {age}M. Chair pt, A of 1.
Meds + letter in green bag. Key safe no. known to crew.
Awaiting patient transport since 11:15, no ETA. Given lunch + tea. PAs up to date.
Will need to go back to ward if not collected by 20:00.""",
        ),
    ],
    "assessment": [
        (
            WARD,
            10,
            """WR {cons} Bed {bed}
{mrs} {age}F. Fall, no #. Postural drop now settled after stopping doxazosin.
Obs stable. Bloods NAD.
MFFD from med point of view.
Plan:
- awaiting OT assessment before d/c can be planned, ref made Mon
- PT aware""",
        ),
        (
            NURSING,
            23,
            """{mr} {age}M bed {bed}
Obs stable, NEWS 1 (chronic). PEG feed tolerated. Repositioned 4 hrly.
Medically optimised. CHC checklist positive, DST mtg still not booked. D/C team chasing.
NOK asking for update, advised to speak to d/c coordinator.""",
        ),
        (
            WARD,
            15,
            """MDT board round
{mrs} {age}F Bed {bed}
Decomp HF - euvolaemic, wt stable 3/7, on PO furosemide.
Medically ready.
SW not yet allocated. Care needs assessment outstanding, can't plan d/c destination until done.
Action: ward clerk to chase social work duty desk.""",
        ),
    ],
    "equipment_adaptation": [
        (
            WARD,
            18,
            """WR {cons}
{mr} {age}M Bed {bed}
Met prostate ca, pain controlled on MST. Wants to be at home.
Medically fit for d/c. Carers sorted, start when he's home.
Plan: hospital bed + pressure mattress ordered for home, delivery awaited - ?Fri""",
        ),
        (
            NURSING,
            12,
            """{mrs}, {age}F, bed {bed}
Obs stable. Mobile w WZF. Washed + dressed w min assist.
MFFD. OT done home visit - needs grab rails and 2nd banister rail before safe to go home. Handyperson service coming next Tues.
Pt keen to get home.""",
        ),
        (
            SUMMARY,
            16,
            """DRAFT D/C SUMMARY
{mrs} {age}F
Dx: L tib/fib #, ORIF. NWB 6/52.
Medically and surgically fit.
D/C on hold - wheelchair and commode not yet delivered by equipment store. Family can support at home once in place.
F/U: # clinic 2/52.""",
        ),
    ],
    "family_decision": [
        (
            WARD,
            20,
            """WR {cons}
{mrs} {age}F Bed {bed}
Vasc dementia, UTI treated. Obs stable. At new baseline.
MFFD.
Three care homes have offered a room. Family yet to decide which one, mtg w them Thurs.
Plan: await family decision""",
        ),
        (
            NURSING,
            11,
            """{mr} {age}M bed {bed}. Has capacity.
Obs stable, MFFD.
POC offered + available from tomorrow but pt not sure he wants carers in the house. Asked for time to think it over.
D/C coordinator to come back tomorrow for his answer.""",
        ),
        (
            WARD,
            25,
            """Geris WR {cons}
{mr} {age}M
Medically optimised 6/7. No acute issues.
Long d/w family. Son wants pt home, dtr feels he needs residential care. Not able to agree today.
Assessments all complete, options explained.
Plan: family to discuss + let us know by Mon.""",
        ),
    ],
    "other": [
        (
            WARD,
            8,
            """WR {cons} Bed {bed}
{mr} 58M. Alcohol related admission, detox complete, CIWA 0.
Obs stable. Indep on ward.
MFFD
NFA. Housing officer looking for emergency accommodation, nothing available yet. Cannot d/c to street.
Plan: housing team to update tomorrow""",
        ),
        (
            WARD,
            6,
            """Surg WR {cons}
{mrs} {age}F
D5 post lap chole while visiting family in area. Drain out, wound clean. LFTs settling.
Medically fit for transfer to local hosp nr home for ongoing care of her long term condition.
Plan: accepted by local hosp, waiting for them to have a bed. Bed managers in contact daily.""",
        ),
        (
            NURSING,
            13,
            """{mr} {age}M bed {bed}
Discitis, on IV ceftriaxone OD, PICC in situ. Obs stable, CRP down to 14.
Fit to go home on IVs. Community IV team has no capacity until next wk so staying in for now.
Indep w all ADLs.""",
        ),
    ],
    "none": [
        (
            WARD,
            2,
            """PTWR {cons}
{mrs} {age}F Bed {bed}
Urosepsis. T 38.4, HR 112, BP 98/54, lactate 2.9.
IV taz, IVF. Catheterised, UO 25ml/hr.
Imp: septic, not MFFD
Plan: cont IV abx, repeat lactate 4/24, bloods am, for full escalation""",
        ),
        (
            NURSING,
            5,
            """{mr} {age}M bed {bed}
New O2 requirement o/n, 4L via NC. NEWS 6, escalated to med reg.
CXR done. IV furosemide given. Fluid restrict 1.5L.
Daily wts. Not for d/c, remains unwell.""",
        ),
        (
            WARD,
            3,
            """WR {cons}
{mr} {age}M Bed {bed}
Chest pain, trop neg x2, ECG NSR. Pain free 24 hrs.
Home today. TTOs done, letter done. Wife on her way to collect.
GP f/u 2/52.""",
        ),
        (
            WARD,
            7,
            """WR {cons}
{mrs} {age}F Bed {bed}
AKI on CKD3. Creat 312 (from 340). K 5.6. Still on IVF.
Not medically ready.
Early d/c planning: may need POC when better, PT/OT to see once well enough.
Plan: rpt U+E am, renal USS today, hold ramipril""",
        ),
    ],
    # --- Deliberately hard cases ---
    "two barriers at once": [
        (
            NURSING,
            5,
            """{mrs} {age}F bed {bed}
MFFD, home today per WR. Obs stable.
TTOs still in pharmacy. Transport booked for 16:00 but will need cancelling if meds not up in time, next slot tomorrow.
Pt sat out + dressed.""",
        ),
        (
            WARD,
            16,
            """WR {cons} Bed {bed}
{mr} {age}M. L basal pneumonia, treated.
Obs stable. MFFD 3/7.
Needs hoist at home + double-up POC QDS.
Hoist not delivered yet. Agency identified but won't confirm start date until hoist in.
Plan: d/c team chasing both""",
        ),
        (
            WARD,
            28,
            """MDT
{mrs} {age}F Bed {bed}
Advanced PD. Medically stable, no changes.
CHC full assessment outstanding, date tbc.
Family also undecided re NH vs home w live in care, want to know funding outcome first.
Plan: review at next MDT""",
        ),
    ],
    "mentioned then resolved": [
        (
            NURSING,
            6,
            """{mrs} {age}F bed {bed}
AM: MFFD, TTOs outstanding, pharmacy chased.
14:00: TTOs now on ward, checked + given to pt.
Dtr collecting at 15:00. Letter printed. Cannula out.""",
        ),
        (
            WARD,
            15,
            """WR {cons}
{mr} {age}M Bed {bed}
Obs stable, MFFD since Mon.
Was waiting on POC - agency has now confirmed, first call tomorrow 5pm.
TTOs ready. Transport booked tomorrow 2pm.
Plan: home tomorrow""",
        ),
        (
            NURSING,
            19,
            """{mrs} {age}F bed {bed}
Obs stable. MFFD.
Hosp bed + commode were holding things up, both delivered to home yest.
POC start still tbc by brokerage, chased again today, no provider found.
Pt upset about delay, time spent w her.""",
        ),
    ],
    "implied, not stated": [
        (
            WARD,
            17,
            """WR {cons} Bed {bed}
{mrs} {age}F. Humeral # - conservative mx, collar + cuff.
Well in self, obs stable, nil medical issues.
Lives alone. Can't wash, dress or do meals one handed. Dtr was helping but gone back to Spain.
Nobody lined up to go in yet. Not safe at home w/o this.
Plan: d/c team aware""",
        ),
        (
            NURSING,
            None,
            """{mr} {age}M
Sat in d/c lounge since 10:30, coat on, bags + meds with him.
Can't manage a car, needs to go on a stretcher.
Rang control again 16:00 - running 5 hrs behind, still in the queue.
Pressure areas checked, sandwich given.""",
        ),
        (
            WARD,
            22,
            """Geris WR {cons}
{mrs} {age}F Bed {bed}
Stable, no new issues. Nil further medical input needed.
Dtr has been to see 3 homes, liked the one nr her. Wants to talk to her brother at the wkend before saying yes.
Room being held til Mon.
Plan: as above""",
        ),
    ],
}


def build_notes(seed: int = DEFAULT_SEED) -> list[Note]:
    """Fill in the invented details, shuffle, and number the notes."""
    rng = random.Random(seed)
    entries = [entry for group in NOTES.values() for entry in group]
    rng.shuffle(entries)
    surnames = rng.sample(SURNAMES, k=len(entries))  # A different surname for each note.

    notes = []
    for number, ((note_type, day, template), surname) in enumerate(
        zip(entries, surnames, strict=True), start=1
    ):
        text = template.format(
            mr=f"Mr {surname}",
            mrs=f"Mrs {surname}",
            age=rng.randint(68, 94),
            bed=f"{rng.choice('ABCD')}{rng.randint(1, 6)}",
            cons=rng.choice(CONSULTANTS),
        )
        notes.append(
            Note(
                note_id=f"SYN-{number:03d}",
                text=text,
                note_type=note_type,
                day_of_admission=day,
                is_synthetic=True,
            )
        )
    return notes


def write_dataset(notes: list[Note], folder: Path, seed: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    lines = [note.model_dump_json() for note in notes]
    (folder / "notes.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    metadata = {"version": DATASET_VERSION, "seed": seed, "note_count": len(notes)}
    (folder / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    # A readable copy for the labeller, with no hint of what each note was written to test.
    parts = [
        "# Synthetic notes to label",
        "All patients are invented. Record your labels in `data/gold/labels.csv`, "
        "following `LABELLING_GUIDE.md`.",
    ]
    for note in notes:
        day = "not recorded" if note.day_of_admission is None else note.day_of_admission
        parts.append(f"## {note.note_id}")
        parts.append(f"Type: {note.note_type}. Day of admission: {day}.")
        parts.append(f"```text\n{note.text}\n```")
    (folder / "notes_to_label.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8")


def write_label_template(notes: list[Note], path: Path) -> bool:
    """Write a sheet with note IDs and empty columns. Returns False if one already exists."""
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(GOLD_COLUMNS)
        for note in notes:
            writer.writerow([note.note_id] + [""] * (len(GOLD_COLUMNS) - 1))
    return True


def check_labels_still_apply(notes: list[Note], current: list[Note], labels_path: Path) -> None:
    """Stop if labels exist for the current notes and the new notes are different.

    IDs are reused, so the old labels would silently be scored against the wrong notes.
    """
    if labels_path.exists() and load_gold(labels_path) and notes != current:
        raise SystemExit(
            f"Stopped: {labels_path.name} already has labels for the current notes, and these "
            "notes are different. Nothing was changed. Move the labels file elsewhere first."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the synthetic ward notes.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    notes = build_notes(args.seed)
    folder = DATA_DIR / "synthetic"
    current = load_notes("synthetic") if (folder / "notes.jsonl").exists() else []
    check_labels_still_apply(notes, current, GOLD_PATH)
    write_dataset(notes, folder, args.seed)
    print(f"Wrote {len(notes)} notes to data/synthetic/")
    if write_label_template(notes, GOLD_PATH):
        print("Wrote an empty label sheet to data/gold/labels.csv")
    else:
        print("Kept the existing data/gold/labels.csv")


if __name__ == "__main__":
    main()
