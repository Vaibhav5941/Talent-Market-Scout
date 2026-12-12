"""Headless Streamlit test: form -> interrupt -> resume -> report."""
from streamlit.testing.v1 import AppTest

from config.settings import BASE_DIR


def app(settings, make_graph):
    test = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=60)
    test.session_state["settings"] = settings
    test.session_state["graph"] = make_graph()
    return test.run()


def test_clarification_flow_in_ui(settings, make_graph):
    test = app(settings, make_graph)
    test.text_input[0].set_value("Engineer")
    test.text_input[1].set_value("Texas")
    test.button[0].click().run()
    assert not test.exception
    thread_id = test.session_state["thread_id"]
    answers = [t for t in test.text_input if t.label.startswith("Which engineering")]
    assert answers
    answers[0].set_value("software")
    next(b for b in test.button if b.label.startswith("Submit answers")).click().run()
    assert not test.exception and test.session_state["thread_id"] == thread_id
    assert "Relevant postings" in [m.label for m in test.metric]
    for page in ("Detailed report", "Export", "Setup"):
        test.sidebar.radio[0].set_value(page).run()
        assert not test.exception


def test_missing_credentials_disable_search(make_graph):
    from config.settings import Settings
    test = app(Settings(), make_graph)
    assert "Adzuna credentials are missing" in test.error[0].value
    assert test.button[0].disabled
