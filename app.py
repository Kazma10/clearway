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
from clearway.models import Barrier, Note, Prediction, SpanMismatchError

OWN_NOTE = "Paste my own"

# Copied word for word from Devin.md. A test checks that they match.
DEFINITIONS = {
    Barrier.HOME_CARE_PACKAGE: "awaiting a package of care at home",
    Barrier.SHORT_TERM_BED: "awaiting rehab / intermediate care / step-down bed",
    Barrier.CARE_HOME_BED: "awaiting a care-home placement",
    Barrier.TAKE_HOME_MEDICINES: "awaiting TTO / discharge medicines",
    Barrier.TRANSPORT: "awaiting patient transport",
    Barrier.ASSESSMENT: "awaiting therapy, social work or funding assessment",
    Barrier.EQUIPMENT_ADAPTATION: "awaiting equipment or home adaptations",
    Barrier.FAMILY_DECISION: "awaiting family or patient decision",
    Barrier.OTHER: "identifiable delay not above",
    Barrier.NONE: "no barrier; patient not yet medically ready, or ready to go",
}


def readable(name: str) -> str:
    """Turn a code name such as home_care_package into "Home care package"."""
    return name.replace("_", " ").capitalize()


def highlighted_note(note: Note, prediction: Prediction) -> str:
    """The note as HTML, with the source span marked. Note text is escaped so it stays text."""
    span = prediction.source_span
    before = html.escape(note.text[: span.start_char])
    quote = html.escape(span.text)
    after = html.escape(note.text[span.end_char :])
    return (
        '<div style="white-space: pre-wrap; overflow-wrap: anywhere; font-size: 0.95rem; '
        "line-height: 1.6; background: #f5f7f8; border-left: 3px solid #0f5c66; "
        'padding: 0.75rem 1rem;">'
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
    with st.container(border=True):
        st.caption(title)
        if isinstance(result, str):
            st.error(result)
            return
        found = result.barrier is not Barrier.NONE
        st.subheader(readable(result.barrier.value) if found else "No barrier", anchor=False)
        st.write(DEFINITIONS[result.barrier])
        # A horizontal container wraps on narrow screens, so the labels are never cut off.
        with st.container(horizontal=True, gap="medium"):
            ready = "Likely" if result.ready_within_48h else "Not likely"
            st.metric("Medically ready in 48h", ready, width="content")
            confidence = f"{result.confidence:.0%}"
            st.metric("Confidence", confidence, help=confidence_help, width="content")
        st.markdown("**Evidence in the note**")
        st.html(highlighted_note(note, result))
        st.caption(f"{result.model_version}, {result.prompt_version}")


st.set_page_config(page_title="Clearway barrier detection", layout="wide")
# Streamlit leaves a large gap at the top of the page by default.
st.html("<style>.stMainBlockContainer { padding-top: 2.5rem; }</style>")
st.title("Clearway", anchor=False)
st.write(
    "Finds what is holding up a patient's discharge, and shows the line in the note that says so."
)

note_side, result_side = st.columns([2, 3], gap="large")

with note_side:
    st.subheader("Ward note", anchor=False)
    examples = {note.note_id: note for note in load_notes("synthetic")}
    choice = st.selectbox("Start from", [OWN_NOTE, *examples])
    example = examples.get(choice)
    # The key includes the choice, so picking another example refreshes the box.
    text = st.text_area(
        "Note text",
        value=example.text if example else "",
        height=240,
        key=f"text-{choice}",
        placeholder="Paste a made-up ward note here",
    )

    note_types = ["ward_round", "nursing", "discharge_summary"]
    left, right = st.columns(2)
    note_type = left.selectbox(
        "Note type",
        note_types,
        index=note_types.index(example.note_type) if example else 0,
        key=f"type-{choice}",
        format_func=readable,
    )
    prompt_version = right.selectbox("Prompt version", available_prompts())
    # The key includes the text, so each confirmation belongs to one exact note. Resetting a shared
    # tick box instead is not safe: a quick click can arrive with the old tick still set.
    confirmed = st.checkbox(
        "I confirm this note is made up",
        key=f"confirmed-{hash(text)}",
    )
    st.caption(
        "No real patient information is allowed, because the text goes to an outside LLM provider."
    )

    # Drop the last result as soon as anything it was based on changes.
    form = (choice, text, note_type, prompt_version)
    if "result" in st.session_state and st.session_state["result"]["form"] != form:
        del st.session_state["result"]

    can_submit = confirmed and bool(text.strip())
    clicked = st.button(
        "Find the barrier", type="primary", disabled=not can_submit, width="stretch"
    )
    # can_submit is checked again because a click can arrive just before the button is disabled.
    if clicked and can_submit:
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

with result_side:
    st.subheader("Suggested barrier", anchor=False)
    st.info("A suggestion for a clinician to confirm. It is not a discharge decision.")
    show_baseline = st.toggle("Compare with the keyword baseline")

    if "result" not in st.session_state:
        with st.container(border=True):
            st.write("No result yet. Add a note, confirm it is made up, then find the barrier.")
    else:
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
                    "Share of keyword matches that point to this barrier. 0% means none found.",
                )
