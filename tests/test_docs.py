from io import BytesIO
import pytest
from citelens.documents import parse, Library
from citelens.search import tokens, lexical, ranked, Chunk
from citelens.settings import config


def test_offsets():
    d = parse("a.md", b"# Intro\n  First  entry.   ")
    assert d.text == "# Intro\nFirst entry."
    b = d.blocks[1]
    assert b.original[b.source(d.text.index("entry")) :] == "entry.   "
    assert b.location == "Intro / Line 2"


def test_word():
    import docx

    stream = BytesIO()
    w = docx.Document()
    w.add_heading("Budget", 1)
    table = w.add_table(2, 1)
    table.cell(0, 0).text = "Price"
    table.cell(1, 0).text = "$30"
    w.save(stream)
    d = parse("x.docx", stream.getvalue())
    assert "Price: $30" in d.text and "Budget" in d.blocks[-1].location and d.flags


def test_pdf():
    import pymupdf as fitz

    p = fitz.open()
    p.new_page()
    p.new_page().insert_text((40, 40), "Tickets")
    d = parse("a.pdf", p.tobytes(), False)
    assert "unreadable" in d.flags[0] and d.blocks[0].page == 2


def test_isolation():
    a, b = Library(), Library()
    for key in ["a.txt", "b.txt"]:
        a.put(key, b"one")
    assert not b.unique() and a.unique()[0].aliases == ["b.txt"]
    a.put("b.txt", b"two")
    a.remove("a.txt")
    assert [x.text for x in a.unique()] == ["two"]
    with pytest.raises(ValueError):
        parse("a.pdf", b"fake")
    with pytest.raises(ValueError):
        config(overlap=1)


def test_search():
    assert tokens("A-43 2025/04/13 4.3%") == ["a-43", "2025/04/13", "4.3%"]
    docs = [parse("a.txt", s) for s in [b"foo", b"bar"]]
    cs = [Chunk(d, 0, 3) for d in docs]
    assert ranked(cs, lexical(cs).get_scores(["bar"]), 1)[0][0].text == "bar"
