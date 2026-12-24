import re
from dataclasses import dataclass

from rank_bm25 import BM25Plus

from .documents import Document
from .settings import digest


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


from collections import defaultdict
from time import perf_counter

import faiss

from .models import cross_scores, embed, encode, prefix


def fixed(doc, a, b, cfg, neural=True):
    text = doc.text[a:b]
    if neural:
        offsets = encode("bge", text, special=False).offsets
    else:
        offsets = [m.span() for m in re.finditer(r"\S+", text)]
    i = 0
    while i < len(offsets):
        j = min(i + cfg.size, len(offsets))
        left = a if not i else a + offsets[i][0]
        while True:
            right = b if j == len(offsets) else a + offsets[j - 1][1]
            if not neural:
                break
            n = max(
                len(encode(k, prefix(k, False) + doc.text[left:right]))
                for k in ["bge", "e5"]
            )
            if n <= cfg.size:
                break
            j -= max(1, n - cfg.size)
            if j <= i:
                raise ValueError("No token fits.")
        yield Chunk(doc, left, right)
        if j == len(offsets):
            break
        i = max(i + 1, j - int((j - i) * cfg.overlap))


def chunks(docs, cfg, policy="fixed", neural=True):
    for d in docs:
        ranges = {}
        for block in d.blocks:
            key = (
                block.page
                if policy != "section"
                else (block.page, block.location.rpartition(" / ")[0])
            )
            if key not in ranges:
                ranges[key] = [block.start, block.end]
            else:
                ranges[key][1] = block.end
        for a, b in ranges.values():
            if policy != "semantic":
                yield from fixed(d, a, b, cfg, neural)
                continue
            spans = [
                (a + m.start(), a + m.end())
                for m in re.finditer(r".+?(?:[.!?](?=\s)|(?=\n)|$)", d.text[a:b], re.M)
            ]
            units = [c for left, right in spans for c in fixed(d, left, right, cfg)]
            if not units:
                continue
            vec = embed("bge", [u.text for u in units])
            start = units[0].start
            for j, u in enumerate(units[1:], 1):
                prev = units[j - 1].end
                long = (
                    max(
                        len(encode(k, prefix(k, False) + d.text[start : u.end]))
                        for k in ["bge", "e5"]
                    )
                    > cfg.size
                )
                if long or (
                    len(encode("bge", d.text[start:prev])) >= cfg.minimum
                    and vec[j] @ vec[j - 1] < cfg.threshold
                ):
                    yield Chunk(d, start, prev)
                    start = u.start
            yield Chunk(d, start, units[-1].end)


def fuse(*lists):
    scores = defaultdict(float)
    values = {}
    for hits in lists:
        for i, (c, _) in enumerate(hits, 1):
            values[c.id] = c
            scores[c.id] += 1 / (60 + i)
    return ranked(list(values.values()), list(scores.values()), len(values))


def rerank(q, hits, n):
    head = [c for c, s in hits[:n]]
    return ranked(head, cross_scores(q, head), n) + hits[n:]


class Index:
    def __init__(self, cs, cfg, dense=None):
        self.cfg = cfg
        self.cs = cs
        self.bm = lexical(cs)
        self.dense = dense
        if dense:
            self.db = faiss.IndexFlatIP(384)
            self.db.add(embed(dense, [c.text for c in cs]))

    def search(self, q, mode):
        timings = {}
        start = perf_counter()
        k = self.cfg.candidates
        if mode != "dense":
            hits = ranked(self.cs, self.bm.get_scores(tokens(q)), k)
            hits = [p for p in hits if p[1] > 0]
            timings["lexical"] = perf_counter() - start
        if mode != "bm25":
            t = perf_counter()
            scores, ids = self.db.search(embed(self.dense, [q], True), len(self.cs))
            dense = ranked([self.cs[j] for j in ids[0]], scores[0], k)
            timings["dense"] = perf_counter() - t
            t = perf_counter()
            hits = dense if mode == "dense" else fuse(hits, dense)
            if mode != "dense":
                timings["fusion"] = perf_counter() - t
            if mode == "rerank":
                t = perf_counter()
                hits = rerank(q, hits, self.cfg.rerank)
                timings["rerank"] = perf_counter() - t
        timings["retrieval"] = perf_counter() - start
        return hits, {k: round(v * 1000, 4) for k, v in timings.items()}


def pack(hits, cfg):
    packed = []
    used = 0
    for c, _ in hits[: cfg.passages]:
        offsets = encode("qa", c.text, special=False).offsets
        room = cfg.budget - used
        if room <= 0:
            break
        if len(offsets) > room:
            c = Chunk(c.doc, c.start, c.start + offsets[room - 1][1])
        n = len(encode("qa", c.text, special=False))
        if n and used + n <= cfg.budget:
            packed.append(c)
            used += n
    return packed, used
