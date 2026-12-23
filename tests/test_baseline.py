import pytest

from clearway.baseline import predict_baseline
from clearway.models import Barrier, Note


def run(text: str):
    note = Note(note_id="T", text=text, note_type="ward_round", is_synthetic=True)
    return predict_baseline(note)


@pytest.mark.parametrize(
    "line, expected",
    [
        ("awaiting package of care", Barrier.HOME_CARE_PACKAGE),
        ("awaiting rehab bed", Barrier.SHORT_TERM_BED),
        ("awaiting nursing home placement", Barrier.CARE_HOME_BED),
        ("TTOs pending", Barrier.TAKE_HOME_MEDICINES),
        ("awaiting hospital transport", Barrier.TRANSPORT),
        ("awaiting social worker", Barrier.ASSESSMENT),
        ("commode delivery outstanding", Barrier.EQUIPMENT_ADAPTATION),
        ("awaiting family decision", Barrier.FAMILY_DECISION),
        ("Obs stable. Eating well.", Barrier.NONE),
    ],
)
def test_each_category(line, expected):
    assert run(f"WR\n{line}").barrier is expected


def test_quotes_the_matching_line_at_the_right_place():
    text = "WR\n\n   TTOs awaited from pharmacy  \nobs stable"
    span = run(text).source_span
    assert span.text == "TTOs awaited from pharmacy"
    assert text[span.start_char : span.end_char] == span.text


def test_a_waiting_word_outweighs_a_passing_mention():
    prediction = run("Transport booked.\nAwaiting TTOs.")
    assert prediction.barrier is Barrier.TAKE_HOME_MEDICINES
    assert prediction.confidence == pytest.approx(2 / 3)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("TTOs given. POC in place.", Barrier.TAKE_HOME_MEDICINES),
        ("POC in place. TTOs given.", Barrier.HOME_CARE_PACKAGE),
        ("TTOs given.\nPOC in place.", Barrier.TAKE_HOME_MEDICINES),
    ],
)
def test_a_tie_goes_to_the_first_mentioned(text, expected):
    assert run(text).barrier is expected


def test_keywords_match_whole_words_only():
    assert run("Pt is not swollen. Epoch noted.").barrier is Barrier.NONE


@pytest.mark.parametrize(
    "text, ready",
    [
        ("MFFD", True),
        ("Medically optimised", True),
        ("Not medically fit", False),
        ("not MFFD", False),
        ("Obs stable", False),
    ],
)
def test_readiness(text, ready):
    assert run(text).ready_within_48h is ready
