import pytest
from pydantic import ValidationError

from clearway.models import Barrier, Note, Prediction, SourceSpan, SpanMismatchError


def make_prediction(**changes) -> Prediction:
    values = {
        "note_id": "TEST-1",
        "ready_within_48h": True,
        "barrier": "home_care_package",
        "source_span": {"text": "MFFD", "start_char": 14, "end_char": 18},
        "confidence": 0.9,
        "model_version": "m",
        "prompt_version": "p",
    }
    return Prediction.model_validate(values | changes)


def test_real_span_is_accepted(note):
    assert make_prediction().verify_against(note).barrier is Barrier.HOME_CARE_PACKAGE


@pytest.mark.parametrize(
    "span",
    [
        {"text": "transport", "start_char": 14, "end_char": 23},  # Not in the note
        {"text": "MFFD", "start_char": 15, "end_char": 19},  # In the note, but elsewhere
        {"text": "mffd", "start_char": 14, "end_char": 18},  # Wrong capitals
        {"text": "MFFD", "start_char": 900, "end_char": 904},  # Past the end
    ],
)
def test_wrong_span_raises(note, span):
    with pytest.raises(SpanMismatchError):
        make_prediction(source_span=span).verify_against(note)


def test_prediction_without_a_span_is_rejected():
    values = make_prediction().model_dump()
    del values["source_span"]
    with pytest.raises(ValidationError):
        Prediction.model_validate(values)
    with pytest.raises(ValidationError):
        make_prediction(source_span=None)


@pytest.mark.parametrize("text, start, end", [("", 0, 0), ("   ", 0, 3), ("MFFD", 0, 9)])
def test_malformed_spans_are_rejected(text, start, end):
    with pytest.raises(ValidationError):
        SourceSpan(text=text, start_char=start, end_char=end)


def test_prediction_for_another_note_is_rejected(note):
    with pytest.raises(ValueError, match="checked against"):
        make_prediction(note_id="TEST-2").verify_against(note)


@pytest.mark.parametrize("change", [{"confidence": 1.1}, {"barrier": "housing"}])
def test_invalid_values_are_rejected(change):
    with pytest.raises(ValidationError):
        make_prediction(**change)


def test_is_synthetic_must_be_stated():
    with pytest.raises(ValidationError):
        Note(note_id="X", text="hello", note_type="nursing")


def test_errors_do_not_contain_note_text(note):
    span = {"text": "SECRET TEXT", "start_char": 0, "end_char": 11}
    with pytest.raises(SpanMismatchError) as mismatch:
        make_prediction(source_span=span).verify_against(note)
    assert "SECRET" not in str(mismatch.value)

    with pytest.raises(ValidationError) as invalid:
        Note(note_id="X", text="SECRET TEXT", note_type="SECRET TEXT", is_synthetic=True)
    assert "SECRET" not in str(invalid.value)
