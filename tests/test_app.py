"""Runs the demo page without a browser, and with the LLM replaced by a fake."""

import pytest
from streamlit.testing.v1 import AppTest

from clearway.data import REPO_ROOT
from clearway.extract import interface
from clearway.extract.interface import FakeLLMClient
from clearway.models import Barrier

NOTE = "MFFD\nawaiting POC <b>today</b>"
ANSWER = {
    "source_quote": "awaiting POC <b>today</b>",
    "barrier": "home_care_package",
    "ready_within_48h": True,
    "confidence": 0.9,
}


def submit(app: AppTest) -> AppTest:
    app.run()
    app.text_area[0].input(NOTE).run()
    app.checkbox[0].check().run()
    app.button[0].click()
    return app.run()


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(interface, "build_client", lambda: FakeLLMClient([ANSWER]))
    return AppTest.from_file(str(REPO_ROOT / "app.py"), default_timeout=30)


def test_shows_the_barrier_and_the_baseline_toggle(app):
    submit(app)
    assert not app.exception
    assert "Home care package" in [item.value for item in app.subheader]
    assert [item.value for item in app.metric] == ["Likely", "90%"]

    # The fake has one answer, so this also proves the toggle does not call the LLM again.
    app.toggle[0].set_value(True).run()
    assert not app.exception and not app.error
    assert len(app.metric) == 4


@pytest.mark.parametrize("barrier", list(Barrier))
def test_shows_the_definition_word_for_word_from_devin_md(monkeypatch, barrier):
    answer = ANSWER | {"barrier": barrier.value}
    monkeypatch.setattr(interface, "build_client", lambda: FakeLLMClient([answer]))
    app = submit(AppTest.from_file(str(REPO_ROOT / "app.py"), default_timeout=30))
    taxonomy = (REPO_ROOT / "Devin.md").read_text(encoding="utf-8")
    line = next(line for line in taxonomy.splitlines() if f"`{barrier.value}`" in line)
    assert line.split("—", 1)[1].strip() in [item.value for item in app.markdown]


def test_needs_confirmation_that_the_note_is_made_up(app):
    app.run()
    app.text_area[0].input(NOTE).run()
    assert app.button[0].disabled


@pytest.mark.parametrize("change", ["edit the text", "pick another note"])
def test_a_different_note_clears_the_confirmation_and_the_old_result(app, change):
    submit(app)
    assert app.metric
    if change == "edit the text":
        app.text_area[0].input("A different note").run()
    else:
        app.selectbox[0].select("SYN-001").run()
    assert not app.exception
    assert app.checkbox[0].value is False
    assert app.button[0].disabled
    assert not app.metric


def test_an_old_result_does_not_come_back(app):
    submit(app)
    app.selectbox[0].select("SYN-001").run()
    app.selectbox[0].select("Paste my own").run()
    assert not app.metric


def test_changing_the_note_type_clears_the_result(app):
    submit(app)
    app.selectbox[1].select("nursing").run()
    assert not app.exception
    assert not app.metric


def test_an_old_tick_does_not_carry_over_to_edited_text(app):
    """A quick click can reach the server with the browser's old tick still set."""
    submit(app)
    old_tick = app.checkbox[0].id
    app.text_area[0].input("A different note")
    app.button[0].click()
    app.run()
    assert not app.exception
    assert app.checkbox[0].id != old_tick
    assert app.button[0].disabled
    assert not app.metric


def test_missing_api_key_is_explained(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    app = submit(AppTest.from_file(str(REPO_ROOT / "app.py"), default_timeout=30))
    assert not app.exception
    assert "ANTHROPIC_API_KEY" in app.error[0].value
