import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient
from citelens.api import app, recent
from citelens.answers import UPLOAD


@pytest.fixture
def client():
    recent.clear()
    with TestClient(app) as c:
        yield c


def test_api(client):
    assert client.get("/health").json()["status"] == "ok"
    assert (
        client.post("/ask", json=dict(question="q", documents=[])).json()["text"]
        == UPLOAD
    )
    bad = [
        dict(name="../a.txt", text="private"),
        dict(name="d.pdf", base64_data="not-base64"),
        dict(name="d.docx", base64_data="QQ=="),
        dict(name="a.txt", text="private", base64_data="AA=="),
    ]
    for item in bad:
        r = client.post("/ask", json=dict(question="q", documents=[item]))
        assert r.status_code == 422 and "private" not in r.text
    assert client.post("/ask", json=dict(question=" ", documents=[])).status_code == 422
    assert (
        client.post(
            "/ask", json={}, headers={"Content-Length": str(20 * 1024**2)}
        ).status_code
        == 413
    )


def test_throttle(client):
    import time

    recent.extend([time.monotonic()] * 30)
    assert client.post("/ask", json={}).status_code == 429


def test_real_api(client):
    import os

    if not os.getenv("CITELENS_MODELS"):
        pytest.skip("Requires local reader")
    r = client.post(
        "/ask",
        json={
            "documents": [
                {
                    "name": "notes--2025-01-01.md",
                    "text": "The project manager is Priya Singh.",
                },
                {
                    "name": "notes--2026-01-01.txt",
                    "text": "The project manager is David Jones.",
                },
            ],
            "question": "Who is the project manager?",
            "as_of": "2025-08-01",
            "mode": "bm25",
        },
    )
    assert r.status_code == 200 and r.json()["text"] == "Priya Singh"
    assert r.json()["claims"][0]["document"] == "notes--2025-01-01.md"
