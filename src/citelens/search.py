import re
from dataclasses import dataclass
from rank_bm25 import BM25Plus
from .settings import digest
from .documents import Document


def tokens(text):
    return re.findall(r"\w+(?:[./_-]\w+)*%?", text.casefold())


@dataclass
class Chunk:
    doc: Document
    start: int
    end: int

    @property
    def id(self):
        return digest([self.doc.id, self.doc.version, self.start, self.end])[:24]

    @property
    def text(self):
        return self.doc.text[self.start : self.end]


def lexical(chunks):
    return BM25Plus([tokens(c.text) or [""] for c in chunks], delta=0)


def ranked(chunks, scores, k):
    return sorted(
        zip(chunks, map(float, scores)), key=lambda pair: (-pair[1], pair[0].id)
    )[:k]
