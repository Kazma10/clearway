"""Keyword baseline: the simple method that the LLM has to beat.

How it works:
1. Look for each category's keywords on each line of the note.
2. A match scores 1, or 2 if the same line also has a waiting word such as "awaiting".
3. The category with the highest total wins. A tie goes to whichever is mentioned first.
4. No matches means `none`.

It is free, instant and works offline. It cannot understand negation, resolved barriers or
anything that is implied, and we leave it that way so the comparison is easy to explain.
"""

import re

from clearway.models import Barrier, Note, Prediction, SourceSpan

BASELINE_MODEL_VERSION = "keyword-baseline"
BASELINE_RULES_VERSION = "keywords-v1"

# \b marks the edge of a word, so "ot" does not match inside "not".
# `other` has no keywords because it is defined as whatever the rest do not cover.
KEYWORDS: dict[Barrier, str] = {
    Barrier.HOME_CARE_PACKAGE: r"\b(poc|package of care|care package|home care|homecare|carers?"
    r"|(od|bd|tds|qds) calls)\b",
    Barrier.SHORT_TERM_BED: r"\b(rehab|rehabilitation|intermediate care|step[- ]down"
    r"|community hospital|pathway 2|p2|d2a bed)\b",
    Barrier.CARE_HOME_BED: r"\b(care home|nursing home|residential home|residential care"
    r"|placement|pathway 3|p3|rh|nh)\b",
    Barrier.TAKE_HOME_MEDICINES: r"\b(ttos?|ttas?|discharge med(s|ications?|icines?)|pharmacy"
    r"|dosette|blister pack)\b",
    Barrier.TRANSPORT: r"\b(transport|pts|ambulance)\b",
    Barrier.ASSESSMENT: r"\b(assessments?|chc|checklist|social worker?|sw|funding|dst"
    r"|(pt|ot|physio) (r/v|review))\b",
    Barrier.EQUIPMENT_ADAPTATION: r"\b(equipment|hospital bed|commode|hoist|key ?safe|grab rails?"
    r"|stairlift|ramp|adaptations?|pressure mattress)\b",
    Barrier.FAMILY_DECISION: r"\b(family|nok|daughter|son|wife|husband)\b.*"
    r"\b(decide|decision|deciding|undecided|unsure|consider(ing)?|choice|choose|choosing)\b",
}

WAITING = r"\b(await(s|ing)?|waiting|pending|chas(e|ed|ing)|delay(ed)?|outstanding|not yet)\b"

READY = (
    r"\b(mffd|mofd|medically (fit|optimi[sz]ed|ready|stable)|fit for (d/c|discharge)"
    r"|home (today|tomorrow))\b"
)
NOT_READY = (
    r"\b(not|nmffd|isn't|no longer)\b[^.\n]{0,15}\b(mffd|mofd|fit|medically|ready)\b|\bnmffd\b"
)


def _found(pattern: str, text: str) -> bool:
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _barriers_in_order(line: str) -> list[Barrier]:
    """The categories with a keyword on this line, in the order they are mentioned."""
    positions = {}
    for barrier, pattern in KEYWORDS.items():
        match = re.search(pattern, line, flags=re.IGNORECASE)
        if match:
            positions[barrier] = match.start()
    return sorted(positions, key=lambda barrier: positions[barrier])


def _lines_with_offsets(text: str) -> list[tuple[int, str]]:
    """Each non-blank line without surrounding spaces, and where it starts in the note."""
    lines = []
    position = 0
    for raw_line in text.splitlines(keepends=True):
        line = raw_line.strip()
        if line:
            lines.append((position + raw_line.index(line), line))
        position += len(raw_line)
    return lines


def predict_baseline(note: Note) -> Prediction:
    lines = _lines_with_offsets(note.text)
    scores: dict[Barrier, int] = {}
    evidence: dict[Barrier, tuple[int, int, str]] = {}  # barrier -> (points, start, line)

    for start, line in lines:
        points = 2 if _found(WAITING, line) else 1
        for barrier in _barriers_in_order(line):
            scores[barrier] = scores.get(barrier, 0) + points
            # Quote the strongest line for each category.
            if barrier not in evidence or points > evidence[barrier][0]:
                evidence[barrier] = (points, start, line)

    if scores:
        # max() returns the first of any tied entries, and dicts keep the order we added them.
        barrier = max(scores, key=lambda name: scores[name])
        _, start, line = evidence[barrier]
        # Share of all points. A rough signal, not a calibrated probability.
        confidence = scores[barrier] / sum(scores.values())
    else:
        barrier = Barrier.NONE
        # Quote the line about medical readiness, or failing that the last line of the note.
        readiness_lines = [item for item in lines if _found(READY, item[1])]
        start, line = readiness_lines[0] if readiness_lines else lines[-1]
        confidence = 0.0  # Finding no keywords is not evidence of anything.

    return Prediction(
        note_id=note.note_id,
        ready_within_48h=_found(READY, note.text) and not _found(NOT_READY, note.text),
        barrier=barrier,
        source_span=SourceSpan(text=line, start_char=start, end_char=start + len(line)),
        confidence=confidence,
        model_version=BASELINE_MODEL_VERSION,
        prompt_version=BASELINE_RULES_VERSION,
    ).verify_against(note)
