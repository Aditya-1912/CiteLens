import csv
import json
import sys


def read_file(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    data = {r["blind_id"]: r for r in rows}
    if len(data) != len(rows):
        raise ValueError("Duplicate blind IDs")
    return data


def compare(a, b):
    result = {}
    for label in ("correct", "supported", "relevant"):
        pairs = [
            (a[k][label], b[k][label])
            for k in a.keys() & b.keys()
            if a[k][label] in ("0", "1") and b[k][label] in ("0", "1")
        ]
        n = len(pairs)
        observed = expected = kappa = None
        if n:
            observed = sum(x == y for x, y in pairs) / n
            expected = (
                sum(
                    sum(x == v for x, y in pairs) * sum(y == v for x, y in pairs)
                    for v in ("0", "1")
                )
                / n**2
            )
            if expected < 1:
                kappa = (observed - expected) / (1 - expected)
        result[label] = dict(n=n, raw=observed, kappa=kappa)
    return result


if __name__ == "__main__":
    print(json.dumps(compare(*map(read_file, sys.argv[1:])), indent=2))
