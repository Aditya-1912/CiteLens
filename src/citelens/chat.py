"""Additional checks for interactive uploads, kept separate from the frozen study."""

import re
from time import perf_counter
from .answers import ask as extract, OUT
from .search import Chunk, tokens
from .models import cross_scores
from .versions import select


def constrained(question, passage):
    """Do not transfer facts across unsupported identifiers or hyphenated modifiers."""
    words = set(tokens(passage))
    for term in tokens(question):
        if ("-" in term or any(c.isdigit() for c in term)) and term not in words:
            if term.isdigit() and len(term) < 3:
                continue
            if term.replace("-", " ") not in passage.casefold():
                return False
    return True


def qualify(claim):
    """Include nearby bounds and units by copying the complete supporting sentence."""
    quote = claim["quote"]
    if (
        len(quote) <= 350
        and re.search(r"\d", claim["text"])
        and re.search(
            r"\b(?:at least|at most|up to|under|over|before|after|approximately|no more than|minimum|maximum|per)\b",
            quote,
            re.I,
        )
    ):
        claim.update(text=quote, start=claim["quote_start"], end=claim["quote_end"])


def ask(db, q, mode="hybrid", threshold=-10, as_of=None):
    t = perf_counter()
    if db:
        db, q = select(db, q, as_of)
        if not db:
            return dict(
                text=OUT, claims=[], abstained=True, reason="no applicable version"
            )
    result = extract(db, q, mode, threshold)
    if not result["claims"]:
        return result
    docs = {c.doc.version: c.doc for c in db.cs}
    supported = []
    for claim in result["claims"]:
        doc = docs[claim["version"]]
        excerpt = Chunk(doc, claim["quote_start"], claim["quote_end"])
        if not constrained(q, excerpt.text):
            continue
        if claim["margin"] < 0:
            # A weak reader span requires an independent positive pair score.
            start = perf_counter()
            score = float(cross_scores(q, [excerpt])[0])
            result["ms"]["support"] = round((perf_counter() - start) * 1000, 3)
            result["support_score"] = score
            if score < 0:
                continue
        qualify(claim)
        supported.append(claim)
    if len(supported) != len(result["claims"]):
        result.update(
            text=OUT, claims=[], abstained=True, reason="insufficient support"
        )
    else:
        result["text"] = " · ".join(c["text"] for c in supported)
    result["total_ms"] = (perf_counter() - t) * 1000
    return result
