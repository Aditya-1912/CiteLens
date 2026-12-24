import os
import pytest
from citelens.search import chunks, Index, pack
from citelens.settings import config
from citelens.documents import parse
from citelens.models import encode, prefix, windows
from citelens.answers import OUT
from citelens.chat import ask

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


def test_near_miss_pdf():
    import pymupdf as fitz

    p = fitz.open()
    p.new_page().insert_text(
        (40, 40),
        "Harbor employee handbook\nFull-time employees receive 18 days of paid leave per year.\nLeave requests must be sent to the HR department at least 10 days in advance.\nThe reimbursement limit for work-related travel is $750.",
    )
    p.new_page().insert_text(
        (40, 40),
        "The main office is located in Pune.\nThe project manager is Priya Singh.\nThe launch date is 17 August 2025.",
    )
    doc = parse("example.pdf", p.tobytes())
    db = Index(list(chunks([doc], config())), config(), "e5")
    valid = {
        "How many days of paid leave are employees entitled to?": "18 days",
        "How early must I submit a leave request?": "at least 10 days",
        "What is the travel reimbursement limit?": "$750",
        "Where is the main office?": "Pune",
        "Who is the project manager?": "Priya Singh",
        "When is the launch?": "17 August 2025",
        "Who is Priya Singh?": "project manager",
        "Which department handles leave requests?": "HR",
    }
    for q, value in valid.items():
        a = ask(db, q)
        assert value in a["text"] and a["claims"][0]["text"] in doc.text
    for q in [
        "What is the CEO's salary?",
        "How many sick days do employees get?",
        "How many annual leave days do part-time employees receive?",
        "What is the capital of India?",
        "Who is the chief executive?",
        "How does photosynthesis work?",
        "What is the office address?",
        "What is the phone number of the HR department?",
    ]:
        assert ask(db, q)["text"] == OUT, q
