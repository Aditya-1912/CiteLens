"""Opt-in version names: manual--2025-01-01.pdf, manual--2026-03-01.pdf."""

from datetime import date
from pathlib import Path
import re
from .search import Index


def revision(name):
    match = re.fullmatch(r"(.+)--(\d{4}-\d\d-\d\d)", Path(name).stem)
    if match:
        try:
            return match[1].casefold(), date.fromisoformat(match[2])
        except ValueError:
            pass
    return None


def select(db, q, as_of=None):
    meta = {c.doc.name: revision(c.doc.name) for c in db.cs}
    if not any(meta.values()):
        return db, q
    date_clause = re.search(r"\bas of (\d{4}-\d\d-\d\d)\b[, ]*", q, re.I)
    if date_clause:
        requested = date.fromisoformat(date_clause[1])
        if as_of and as_of != requested:
            raise ValueError("Conflicting dates")
        as_of = requested
        q = (q[: date_clause.start()] + q[date_clause.end() :]).strip()
    if not as_of:
        return db, q
    latest = {}
    for v in meta.values():
        if v and v[1] <= as_of:
            latest[v[0]] = max(latest.get(v[0], date.min), v[1])
    names = {n for n, v in meta.items() if not v or v[1] == latest.get(v[0])}
    cs = [c for c in db.cs if c.doc.name in names]
    if not cs:
        return None, q
    if len(cs) == len(db.cs):
        return db, q
    return Index(cs, db.cfg, db.dense), q
