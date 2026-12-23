"""The data shapes used everywhere in Clearway.

Safety rule: a prediction must quote a real line from the note. That is enforced here, by
`Prediction.verify_against(note)`, so that a hallucinated quote raises an error.

Privacy rule: error messages never include note text. That is why the config below hides the
input values that pydantic would normally print.
"""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Barrier(StrEnum):
    """The fixed barrier taxonomy from Devin.md. Do not add, remove or rename categories."""

    HOME_CARE_PACKAGE = "home_care_package"
    SHORT_TERM_BED = "short_term_bed"
    CARE_HOME_BED = "care_home_bed"
    TAKE_HOME_MEDICINES = "take_home_medicines"
    TRANSPORT = "transport"
    ASSESSMENT = "assessment"
    EQUIPMENT_ADAPTATION = "equipment_adaptation"
    FAMILY_DECISION = "family_decision"
    OTHER = "other"
    NONE = "none"


NoteType = Literal["ward_round", "nursing", "discharge_summary"]


class SpanMismatchError(ValueError):
    """The quoted span is not in the note at the stated position."""


class StrictModel(BaseModel):
    """Shared settings: reject unknown fields, and keep note text out of error messages."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Note(StrictModel):
    note_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    note_type: NoteType
    day_of_admission: int | None = Field(default=None, ge=0)
    is_synthetic: bool  # No default on purpose: whoever loads a note has to state this.

    @model_validator(mode="after")
    def check_not_blank(self) -> "Note":
        if not self.text.strip():
            raise ValueError("note text is blank")
        return self


class SourceSpan(StrictModel):
    """An exact quote. `end_char` is exclusive, so note.text[start_char:end_char] == text."""

    text: str = Field(min_length=1)
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)

    @model_validator(mode="after")
    def check_quote_and_length(self) -> "SourceSpan":
        if not self.text.strip():
            raise ValueError("source span is blank")
        if self.end_char - self.start_char != len(self.text):
            raise ValueError("source span offsets do not match the length of the quoted text")
        return self


class Prediction(StrictModel):
    """A suggestion for a clinician to confirm. It is never a discharge decision."""

    note_id: str = Field(min_length=1)
    ready_within_48h: bool
    barrier: Barrier
    source_span: SourceSpan  # Required for every barrier, including `none`.
    confidence: float = Field(ge=0, le=1)
    model_version: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)

    def verify_against(self, note: Note) -> "Prediction":
        """Raise SpanMismatchError unless the quote really is in this note at these offsets."""
        if self.note_id != note.note_id:
            raise ValueError(f"prediction for {self.note_id} was checked against {note.note_id}")
        span = self.source_span
        if note.text[span.start_char : span.end_char] != span.text:
            raise SpanMismatchError(
                f"{note.note_id}: quoted text is not in the note at "
                f"characters {span.start_char}-{span.end_char}"
            )
        return self


class GoldLabel(StrictModel):
    """A human label. Only the clinical team creates these."""

    note_id: str = Field(min_length=1)
    barrier: Barrier
    ready_within_48h: bool
    labeller_id: str = Field(min_length=1)
    notes: str = ""
