from io import BytesIO
import zipfile
import pytest
from citelens.assets import fetch_one
from citelens.documents import parse, Library
from citelens.search import chunks
from citelens.settings import config, digest


def test_bad_input(tmp_path):
    for name, data in [
        ("bad.txt", b"\0content"),
        ("bad.md", b"\xff"),
        ("foo.exe", b"code"),
        ("bad.pdf", b"abc"),
    ]:
        with pytest.raises(ValueError):
            parse(name, data)
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("wrong", "bad")
    with pytest.raises(ValueError):
        parse("x.docx", buf.getvalue())
    p = tmp_path / "file"
    p.write_bytes(b"bad")
    with pytest.raises(ValueError):
        fetch_one((p, "https://example.invalid", digest(b"correct")))
    assert p.read_bytes() == b"bad"


def test_margins_and_boundaries():
    import pymupdf as fitz

    p = fitz.open()
    for i in range(3):
        page = p.new_page()
        page.insert_text((20, 40), "Repeated header")
        page.insert_text((20, 90), f"Chapter {i}")
        page.insert_text((20, 200), "Repeated footer")
    d = parse("x.pdf", p.tobytes())
    assert "Repeated" not in d.text
    assert [c.text for c in chunks([d], config(), neural=False)] == [
        "Chapter 0",
        "Chapter 1",
        "Chapter 2",
    ]


def test_near():
    lib = Library()
    for name, amount in [("a.md", "100"), ("b.md", "102")]:
        lib.put(name, (" ".join(str(i) for i in range(100)) + " " + amount).encode())
    a, b = lib.unique()
    assert b.near == [a.name] and a.version != b.version


def test_version_selection():
    from citelens.versions import select
    from citelens.search import Index

    docs = [
        parse("plan--" + day + ".md", day.encode())
        for day in ["2024-01-01", "2025-01-01"]
    ]
    db = Index(list(chunks(docs, config(), neural=False)), config())
    old, q = select(db, "As of 2024-12-01, what is the policy?")
    assert q == "what is the policy?" and [c.text for c in old.cs] == ["2024-01-01"]
    assert not select(db, "As of 2001-01-01, what is the policy?")[0]
    assert len(select(db, "Compare plans")[0].cs) == 2


def test_section_ranges():
    d = parse("x.md", b"# Costs\nCharge $12\n# Scope\nMembers only")
    assert [c.text for c in chunks([d], config(), "section", False)] == [
        "# Costs\nCharge $12",
        "# Scope\nMembers only",
    ]


def test_frozen_recall_fixture():
    from citelens.search import Index
    from citelens.settings import read
    from citelens.evidence import metrics

    baseline = read("tests/fixtures/recall-v1.json")
    docs = []
    queries = []
    for team in baseline["teams"]:
        for topic, description, question in baseline["topics"]:
            text = f"{team} office handbook. For {topic}, {description}."
            d = parse(f"{team}-{topic}.txt", text.encode())
            docs.append(d)
            queries.append(
                (
                    question + f" in {team}?",
                    [[dict(doc=d.name, version=d.version, start=0, end=len(d.text))]],
                )
            )
    db = Index(list(chunks(docs, config(), neural=False)), config())
    scores = []
    for q, groups in queries:
        hits, _ = db.search(q, "bm25")
        scores.append(metrics(groups, [c for c, _ in hits], db.cs, [])["R5"])
    assert len(scores) == baseline["n"]
    assert (
        sum(scores) / len(scores)
        >= baseline["recall_at_5"] - baseline["allowed_absolute_drop"]
    )
