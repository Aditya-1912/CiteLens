import os
import pytest
from citelens.search import chunks, Index, pack
from citelens.settings import config
from citelens.documents import parse
from citelens.models import encode, prefix, windows
from citelens.answers import ask, OUT

pytestmark = pytest.mark.skipif(
    not os.getenv("CITELENS_MODELS"), reason="Requires verified local weights"
)


def test_windows():
    d = parse("x.txt", ("Overlapping paragraphs. " * 350).encode())
    cfg = config(size=128, budget=100)
    cs = list(chunks([d], cfg))
    for c in cs:
        for name in ["bge", "e5"]:
            assert len(encode(name, prefix(name, False) + c.text)) <= 128
    assert all(len(e) <= 512 for _, e in windows("cross", "q", d.text, 512))
    assert pack([(c, 1) for c in cs], cfg)[1] == 100


def test_real_pdf():
    import pymupdf as fitz

    p = fitz.open()
    for text in [
        "The North Pier library opens at 9 AM on weekdays.\nVisitors can borrow up to seven books at a time.",
        "The standard loan period is 21 days.\nThe library director is Maya Patel.\nMembership costs 12 dollars per year.",
    ]:
        p.new_page().insert_text((50, 50), text)
    d = parse("handbook.pdf", p.tobytes())
    db = Index(list(chunks([d], config())), config(), "e5")
    from pathlib import Path
    from citelens.settings import read

    threshold = (
        read("results/freeze.json")["threshold"]
        if Path("results/freeze.json").exists()
        else -8
    )
    for question, expected, page in [
        ("Who is the library director?", "Maya Patel", 2),
        ("When does the library open?", "9 AM", 1),
        ("How many books can I borrow?", "up to seven books", 1),
        ("What is the standard loan period?", "21 days", 2),
        ("How much is membership?", "12 dollars", 2),
    ]:
        a = ask(db, question, "hybrid", threshold)
        assert expected in a["text"] and a["claims"][0]["location"].startswith(
            f"Page {page}"
        )
    for q in [
        "Who won the World Cup?",
        "What is the capital of France?",
        "What is the library's phone number?",
        "When does the library close?",
        "How much is the late fee?",
        "Who founded the library?",
        "When does the library open on Sunday?",
    ]:
        assert ask(db, q, "hybrid", threshold)["text"] == OUT
