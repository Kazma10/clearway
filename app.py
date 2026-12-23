"""Demo page: paste a note, see the suggested barrier and the line that supports it.

    streamlit run app.py

Nothing typed here is saved to disk or written to a log.
"""

import html

import streamlit as st

from clearway.baseline import predict_baseline
from clearway.data import load_notes
from clearway.extract.interface import LLMOutputError, build_client
from clearway.extract.pipeline import available_prompts, load_prompt, predict
from clearway.models import Note, Prediction, SpanMismatchError

OWN_NOTE = "Paste my own"


def highlighted_note(note: Note, prediction: Prediction) -> str:
    """The note as HTML, with the source span marked. Note text is escaped so it stays text."""
    span = prediction.source_span
    before = html.escape(note.text[: span.start_char])
    quote = html.escape(span.text)
    after = html.escape(note.text[span.end_char :])
    return (
        '<div style="white-space: pre-wrap; font-family: monospace; font-size: 0.9rem; '
        'border: 1px solid #8888; border-radius: 6px; padding: 0.8rem;">'
        f'{before}<mark style="background: #ffe066; color: #111;">{quote}</mark>{after}</div>'
    )


def ask_llm(note: Note, prompt_version: str) -> Prediction | str:
    """Return a prediction, or a message explaining why there isn't one."""
    try:
        return predict(note, build_client(), load_prompt(prompt_version))
    except SpanMismatchError:
        return "Rejected: the model quoted text that is not in the note."
    except LLMOutputError:
        return "Rejected: the model did not return a usable answer."
    except RuntimeError as error:  # No API key
        return str(error)
    except Exception as error:  # Network or provider problem. Show the type only, not the note.
        return f"The LLM request failed ({type(error).__name__}). Please try again."


def show_result(title: str, note: Note, result: Prediction | str, confidence_help: str) -> None:
    st.subheader(title)
    if isinstance(result, str):
        st.error(result)
        return
    st.metric("Suggested barrier", result.barrier.value)
    left, right = st.columns(2)
    left.metric("Confidence", f"{result.confidence:.0%}", help=confidence_help)
    right.metric("Likely medically ready in 48h", "Yes" if result.ready_within_48h else "No")
    st.caption("Highlighted: the line this suggestion is based on")
    st.html(highlighted_note(note, result))
    st.caption(f"{result.model_version}, {result.prompt_version}")


st.set_page_config(page_title="Clearway barrier detection", layout="wide")
st.title("Clearway: discharge barrier detection")
st.info("Each result is a suggestion for a clinician to confirm. It is not a discharge decision.")

examples = {note.note_id: note for note in load_notes("synthetic")}
choice = st.selectbox("Note", [OWN_NOTE, *examples])
example = examples.get(choice)
# The key includes the choice, so picking another example refreshes the box.
text = st.text_area(
    "Ward note", value=example.text if example else "", height=220, key=f"text-{choice}"
)

note_types = ["ward_round", "nursing", "discharge_summary"]
left, right = st.columns(2)
note_type = left.selectbox(
    "Note type",
    note_types,
    index=note_types.index(example.note_type) if example else 0,
    key=f"type-{choice}",
)
prompt_version = right.selectbox("Prompt version", available_prompts())
show_baseline = st.toggle("Compare with the keyword baseline")
# The key includes the text, so each confirmation belongs to one exact note. Resetting a shared
# tick box instead is not safe: a quick click can arrive with the old tick still set.
confirmed = st.checkbox(
    "This note is made up. It contains no real patient information.",
    key=f"confirmed-{hash(text)}",
    help="The text is sent to an outside LLM provider, so real notes are not allowed.",
)

# Drop the last result as soon as anything it was based on changes.
form = (choice, text, note_type, prompt_version)
if "result" in st.session_state and st.session_state["result"]["form"] != form:
    del st.session_state["result"]

can_submit = confirmed and bool(text.strip())
# can_submit is checked again because a click can arrive just before the button is disabled.
if st.button("Find the barrier", type="primary", disabled=not can_submit) and can_submit:
    submitted = Note(
        note_id=example.note_id if example else "PASTED",
        text=text,
        note_type=note_type,
        day_of_admission=example.day_of_admission if example else None,
        is_synthetic=True,
    )
    with st.spinner("Reading the note..."):
        # Kept in the session so that the comparison toggle does not call the LLM again.
        st.session_state["result"] = {
            "form": form,
            "note": submitted,
            "llm": ask_llm(submitted, prompt_version),
            "baseline": predict_baseline(submitted),
        }

if "result" in st.session_state:
    result = st.session_state["result"]
    columns = st.columns(2 if show_baseline else 1)
    with columns[0]:
        show_result(
            "LLM", result["note"], result["llm"], "The model's own estimate. Not calibrated."
        )
    if show_baseline:
        with columns[1]:
            show_result(
                "Keyword baseline",
                result["note"],
                result["baseline"],
                "Share of keyword matches that point to this barrier. 0% means none were found.",
            )
