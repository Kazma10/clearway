import pytest

from clearway.data import load_gold, load_notes
from clearway.models import Barrier
from scripts.generate_notes import (
    NOTES,
    build_notes,
    check_labels_still_apply,
    write_label_template,
)

HEADER = "note_id,barrier,ready_within_48h,labeller_id,notes\n"


def test_forty_notes_and_the_same_seed_repeats_them():
    notes = build_notes(seed=1)
    assert len(notes) == 40
    assert notes == build_notes(seed=1)
    assert notes != build_notes(seed=2)
    assert all(note.is_synthetic for note in notes)
    assert all(len(NOTES[barrier.value]) >= 3 for barrier in Barrier)


def test_committed_notes_match_the_generator():
    assert load_notes("synthetic") == build_notes()


def test_label_template_is_blank_and_never_overwritten(tmp_path):
    path = tmp_path / "labels.csv"
    notes = build_notes()
    assert write_label_template(notes, path) is True
    assert load_gold(path) == {}

    path.write_text(HEADER + "SYN-001,none,true,CW,\n")
    assert write_label_template(notes, path) is False
    assert load_gold(path)["SYN-001"].labeller_id == "CW"


def test_labelled_notes_cannot_be_replaced_by_different_ones(tmp_path):
    path = tmp_path / "labels.csv"
    old, new = build_notes(seed=1), build_notes(seed=2)
    write_label_template(old, path)
    check_labels_still_apply(new, old, path)  # Blank labels: fine to replace the notes.

    path.write_text(HEADER + "SYN-001,none,true,CW,\n")
    check_labels_still_apply(old, old, path)  # Same notes: labels still apply.
    with pytest.raises(SystemExit, match="Nothing was changed"):
        check_labels_still_apply(new, old, path)


def test_labels_saved_from_excel_load(tmp_path):
    path = tmp_path / "labels.csv"
    path.write_text(
        "\ufeff" + HEADER + "SYN-001,transport,TRUE,CW,\nSYN-002,,,,\n", encoding="utf-8"
    )
    labels = load_gold(path)
    assert list(labels) == ["SYN-001"]
    assert labels["SYN-001"].ready_within_48h is True


@pytest.mark.parametrize("row", ["SYN-001,transport,,CW,", "SYN-001,transprot,true,CW,"])
def test_bad_label_rows_raise(tmp_path, row):
    path = tmp_path / "labels.csv"
    path.write_text(HEADER + row + "\n")
    with pytest.raises(ValueError, match="row 2"):
        load_gold(path)


def test_non_synthetic_notes_are_refused(tmp_path):
    (tmp_path / "bad").mkdir()
    (tmp_path / "bad" / "notes.jsonl").write_text(
        '{"note_id": "R1", "text": "x", "note_type": "nursing", "is_synthetic": false}\n'
    )
    with pytest.raises(PermissionError):
        load_notes("bad", data_dir=tmp_path)
