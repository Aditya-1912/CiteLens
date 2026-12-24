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
