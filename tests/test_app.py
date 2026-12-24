from streamlit.testing.v1 import AppTest
from citelens.answers import UPLOAD
from citelens.documents import Library


def test_empty_and_clear():
    app = AppTest.from_file("app.py", default_timeout=20).run()
    assert not app.exception
    app.chat_input[0].set_value("What time?").run()
    assert any(x.value == UPLOAD for x in app.text)
    app.button[0].click().run()
    assert not app.session_state["messages"]


def test_broken_index(monkeypatch):
    def fail(name):
        raise ValueError("Missing")

    monkeypatch.setattr("citelens.models.model", fail)
    app = AppTest.from_file("app.py", default_timeout=20)
    lib = Library()
    lib.put("a.txt", b"Hello")
    app.session_state["library"] = lib
    app.run()
    assert not app.exception and app.error and "index" not in app.session_state


def test_measurement_views():
    from pathlib import Path
    import pytest

    if not Path("results/summary.json").exists():
        pytest.skip("No measured research in this checkout")
    for fn in ["evaluate_page", "failure_page"]:
        app = AppTest.from_string(
            f"from citelens.views import {fn}\n{fn}()", default_timeout=20
        ).run()
        assert not app.exception
        if fn == "evaluate_page":
            app.selectbox[0].select("date").run()
            assert (
                not app.exception
                and len(app.metric) == 3
                and "3 questions per system" in " ".join(x.value for x in app.caption)
            )
        else:
            app.selectbox[0].select("bm25").run()
            assert not app.exception and app.expander
