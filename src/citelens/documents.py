"""One canonical character interval per source block. Never paginate flowing text."""

import re
import zipfile
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

from .settings import digest

MAX_BYTES = 12 * 1024**2
MAX_CHARS = 800_000


@dataclass
class Block:
    start: int
    end: int
    location: str
    page: int | None
    original: str
    # Sparse changes in original offset minus canonical offset.
    mapping: list

    def source(self, i):
        i -= self.start
        return i + next((delta for pos, delta in reversed(self.mapping) if pos <= i), 0)


@dataclass
class Document:
    name: str
    version: str
    text: str = ""
    blocks: list = field(default_factory=list)
    flags: list = field(default_factory=list)
    aliases: list = field(default_factory=list)
    near: list = field(default_factory=list)

    @property
    def id(self):
        return digest(self.name)[:16]

    def add(self, raw, location, page=None):
        parts = []
        mapping = []
        delta = 0
        for m in re.finditer(r"\S+|\s+", raw):
            piece = m.group()
            if piece.isspace():
                if not parts or m.end() == len(raw):
                    continue
                piece = " "
            parts.append(piece)
            if len(parts) == 1 and m.start():
                delta = m.start()
                mapping.append((0, delta))
            if len(piece) < len(m.group()):
                delta += len(m.group()) - len(piece)
                mapping.append((m.end() - delta, delta))
        value = "".join(parts)
        if not value:
            return
        if self.text:
            self.text += "\n"
        start = len(self.text)
        self.text += value
        self.blocks.append(Block(start, len(self.text), location, page, raw, mapping))
        if len(self.text) > MAX_CHARS or len(self.blocks) > 15000:
            raise ValueError("Too much extracted text.")

    def location(self, a, b):
        hits = [x for x in self.blocks if x.start < b and x.end > a]
        if not hits:
            raise ValueError("Missing source interval")
        return hits[0].location + (
            " – " + hits[-1].location if hits[0].location != hits[-1].location else ""
        )


def pdf(doc, data, ocr):
    import pymupdf as fitz

    if not data.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF signature.")
    with fitz.open(stream=data, filetype="pdf") as pdf:
        if pdf.needs_pass or not 1 <= len(pdf) <= 200:
            raise ValueError("Locked PDF or page limit exceeded.")
        pages = []
        from collections import Counter

        edges = Counter()
        for no, p in enumerate(pdf, 1):
            blocks = [
                b[4]
                for b in p.get_text("blocks", sort=True)
                if b[6] == 0 and b[4].strip()
            ]
            if not blocks and ocr and p.rect.get_area() < 2e6:
                try:
                    blocks = [
                        p.get_text(
                            textpage=p.get_textpage_ocr(
                                language="eng", dpi=150, full=True
                            )
                        )
                    ]
                    doc.flags.append(f"Page {no} · OCR, verify manually")
                except Exception:
                    doc.flags.append(f"Page {no} · OCR unavailable")
            if not any(b.strip() for b in blocks):
                doc.flags.append(f"Page {no} · unreadable")
            if blocks:
                edges.update({blocks[0], blocks[-1]})
            pages.append(blocks)
            if sum(len(b) for page in pages for b in page) > 2 * MAX_CHARS:
                raise ValueError("PDF text limit exceeded.")
        for no, blocks in enumerate(pages, 1):
            for i, b in enumerate(blocks):
                if (
                    len(blocks) >= 3
                    and i in (0, len(blocks) - 1)
                    and len(b) < 80
                    and edges[b] >= max(3, 0.8 * len(pages))
                ):
                    doc.flags.append(f"Page {no} · repeated margin omitted")
                    continue
                doc.add(b, f"Page {no} · block {i + 1}", no)
        doc.flags.append("PDF reading order and table headers may need verification.")


def word(doc, data):
    import docx
    from docx.table import Table

    with zipfile.ZipFile(BytesIO(data)) as z:
        if (
            len(z.infolist()) > 1000
            or sum(x.file_size for x in z.infolist()) > 40 * 1024**2
            or "word/document.xml" not in z.namelist()
        ):
            raise ValueError("Unsafe DOCX size or structure.")
    headings = []
    for i, item in enumerate(docx.Document(BytesIO(data)).iter_inner_content(), 1):
        if isinstance(item, Table):
            doc.flags.append(f"Table {i} · first row assumed to contain headers")
            for j, row in enumerate(item.rows, 1):
                cells = [c.text for c in row.cells]
                if j == 1:
                    headers = cells
                doc.add(
                    " | ".join(
                        c if j == 1 else f"{h}: {c}" for h, c in zip(headers, cells)
                    ),
                    " / ".join(headings + [f"Table {i} · row {j}"]),
                )
        else:
            match = re.match(r"Heading (\d+)", item.style.name)
            if match:
                headings = headings[: int(match[1]) - 1] + [item.text]
            doc.add(item.text, " / ".join(headings + [f"Paragraph {i}"]))


def parse(name, data, ocr=True):
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Empty file or file over 12 MiB.")
    doc = Document(Path(name).name, digest(data))
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        pdf(doc, data, ocr)
    elif ext == ".docx":
        word(doc, data)
    elif ext in {".md", ".markdown", ".txt"}:
        text = data.decode("utf-8-sig")
        if "\0" in text:
            raise ValueError("Expected UTF-8 text.")
        headings = []
        for i, line in enumerate(text.splitlines(), 1):
            m = re.match(r"^(#{1,6})\s+(.+)", line) if ext != ".txt" else None
            if m:
                headings = headings[: len(m[1]) - 1] + [m[2]]
            doc.add(line, " / ".join(headings + [f"Line {i}"]))
    else:
        raise ValueError("Unsupported file type.")
    if not doc.text:
        raise ValueError("No readable text. Check OCR or supply a text copy.")
    return doc


class Library:
    def __init__(self):
        self.files = {}

    def put(self, name, data):
        doc = parse(name, data)
        updated = self.files | {name: doc}
        if len(updated) > 20 or sum(len(d.text) for d in updated.values()) > 1500000:
            raise ValueError("Session capacity reached.")
        self.files = updated

    def remove(self, name):
        self.files.pop(name, None)

    def unique(self):
        seen = {}
        shingles = {}
        for doc in self.files.values():
            doc.aliases = []
            doc.near = []
            key = digest(doc.text)
            if key in seen:
                seen[key].aliases.append(doc.name)
                continue
            words = doc.text.lower().split()
            grams = set(zip(words, words[1:], words[2:]))
            for k, other in shingles.items():
                if grams and len(grams & other) / len(grams | other) > 0.85:
                    doc.near.append(seen[k].name)
            shingles[key] = grams
            seen[key] = doc
        return list(seen.values())
