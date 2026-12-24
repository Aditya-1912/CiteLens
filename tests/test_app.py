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
