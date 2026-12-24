from collections import Counter
import re
from .search import tokens
from .answers import validate_claim
from .evidence import covered
from .search import Chunk


def ratio(x, n):
    return x / n if n else None


def grade(q, answer, context):
    claims = answer["claims"]
    valid = [validate_claim(c, context) for c in claims]
    if not all(valid):
        raise ValueError("Invalid citation")
    if answer["abstained"] != (not claims):
        raise ValueError("Inconsistent refusal")
    ref = tokens(q["reference"])
    got = [] if not claims else tokens(answer["text"])
    common = (Counter(ref) & Counter(got)).total()
    supported = 0
    for claim in claims:
        doc = next(c.doc for c in context if c.id == claim["citation"])
        excerpt = Chunk(doc, claim["quote_start"], claim["quote_end"])
        if all(t in ref for t in tokens(claim["text"])) and any(
            covered([excerpt], s) for g in q["groups"] for s in g
        ):
            supported += 1

    def quantities(text):
        return re.findall(
            r"\d+(?:\.\d+)?(?:\s*(?:seconds?|bytes?|minutes?|days?|%))?", text.lower()
        )

    return dict(
        em=int(got == ref),
        f1=2 * common / (len(ref) + len(got)),
        numeric=int(quantities(q["reference"]) == quantities(answer["text"]))
        if q["type"] == "number"
        else None,
        claims=len(claims),
        valid=sum(valid),
        supported=supported,
    )


def aggregate(rows):
    out = {}
    pos = [r for r in rows if not r["answerable"]]
    neg = [r for r in rows if r["answerable"]]
    answered = [r for r in neg if not r["answer"]["abstained"]]
    tp = sum(r["answer"]["abstained"] for r in pos)
    fp = len(neg) - len(answered)
    fn = len(pos) - tp
    out.update(
        tp=tp,
        fp=fp,
        tn=len(answered),
        fn=fn,
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, len(pos)),
        abstention_f1=ratio(2 * tp, 2 * tp + fn + fp),
        false_answer=ratio(fn, len(pos)),
        false_refusal=ratio(fp, len(neg)),
        coverage=ratio(len(answered), len(neg)),
    )
    for suffix, items in [("", neg), ("_answered", answered)]:
        for key in ("em", "f1", "numeric"):
            vals = [r["grade"][key] for r in items if r["grade"][key] is not None]
            out[key + suffix] = ratio(sum(vals), len(vals))
            out[key + suffix + "_n"] = len(vals)
    counts = {
        k: sum(r["grade"][k] for r in rows) for k in ["claims", "valid", "supported"]
    }
    out.update(counts)
    out.update(
        validity=ratio(counts["valid"], counts["claims"]),
        support_proxy=ratio(counts["supported"], counts["claims"]),
        cited_claims=ratio(counts["valid"], counts["claims"]),
        input_tokens=sum(r["answer"]["input_tokens"] for r in rows),
        output_tokens=sum(r["answer"]["output_tokens"] for r in rows),
    )
    return out
