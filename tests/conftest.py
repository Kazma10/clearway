import pytest

from clearway.models import Note


@pytest.fixture
def note() -> Note:
    return Note(
        note_id="TEST-1",
        text="WR Dr Example\nMFFD.\nPlan: awaiting POC, no start date",
        note_type="ward_round",
        day_of_admission=3,
        is_synthetic=True,
    )


@pytest.fixture
def good_answer() -> dict:
    """What a well-behaved LLM would return for the note above."""
    return {
        "source_quote": "Plan: awaiting POC, no start date",
        "barrier": "home_care_package",
        "ready_within_48h": True,
        "confidence": 0.9,
    }
