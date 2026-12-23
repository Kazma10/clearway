"""Loading notes and gold labels from disk."""

import csv
import hashlib
import json
from pathlib import Path

from pydantic import ValidationError

from clearway.models import GoldLabel, Note

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
GOLD_PATH = DATA_DIR / "gold" / "labels.csv"

GOLD_COLUMNS = ["note_id", "barrier", "ready_within_48h", "labeller_id", "notes"]


def file_hash(path: Path) -> str:
    """A short fingerprint of a file. It changes if even one character changes."""
    # Git may convert line endings on Windows, so normalise them before hashing.
    content = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(content).hexdigest()[:12]


def load_notes(dataset: str, data_dir: Path = DATA_DIR) -> list[Note]:
    """Load data/<dataset>/notes.jsonl (one JSON note per line).

    Refuses anything not marked synthetic. Lift this only once a real dataset has been approved
    and recorded in DATA_SOURCES.md.
    """
    path = data_dir / dataset / "notes.jsonl"
    notes = [
        Note.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    for note in notes:
        if not note.is_synthetic:
            raise PermissionError(f"{note.note_id} is not synthetic, so it cannot be used yet")
    if len({note.note_id for note in notes}) != len(notes):
        raise ValueError(f"duplicate note_id in {path.name}")
    return notes


def dataset_version(dataset: str, data_dir: Path = DATA_DIR) -> str:
    """For example "synthetic-v1 (sha256:1a2b3c...)": the declared name plus a fingerprint."""
    folder = data_dir / dataset
    declared = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))["version"]
    return f"{declared} (sha256:{file_hash(folder / 'notes.jsonl')})"


def load_gold(path: Path = GOLD_PATH) -> dict[str, GoldLabel]:
    """Load the labels that have been filled in. Rows with no label yet are skipped.

    A half-filled or misspelt row raises an error, because skipping it silently would change
    the accuracy figure without anyone noticing.
    """
    labels: dict[str, GoldLabel] = {}
    # utf-8-sig copes with the invisible marker that Excel adds to the start of CSV files.
    with path.open(encoding="utf-8-sig", newline="") as file:
        for row_number, row in enumerate(csv.DictReader(file), start=2):
            values = {column: (row.get(column) or "").strip() for column in GOLD_COLUMNS}
            if not any(values[column] for column in GOLD_COLUMNS[1:]):
                continue
            try:
                label = GoldLabel.model_validate(values)
            except ValidationError as error:
                fields = ", ".join(str(problem["loc"][0]) for problem in error.errors())
                raise ValueError(
                    f"{path.name} row {row_number}: missing or invalid value for {fields}"
                ) from None
            if label.note_id in labels:
                raise ValueError(f"{path.name} row {row_number}: {label.note_id} is repeated")
            labels[label.note_id] = label
    return labels
