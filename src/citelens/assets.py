from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import sleep

from .documents import parse
from .settings import atomic, digest, read


def fetch_one(item):
    path, url, expected = item
    path = Path(path)
    if path.exists():
        data = path.read_bytes()
    else:
        import requests

        for attempt in range(3):
            try:
                r = requests.get(url, timeout=(15, 180))
                r.raise_for_status()
                data = r.content
                break
            except requests.RequestException:
                if attempt == 2:
                    raise
                sleep(2**attempt)
    if digest(data) != expected:
        raise ValueError(f"SHA-256 drift at {path}. Inspect before replacing.")
    if not path.exists():
        atomic(path, data)


def assets(names=(), corpus=False):
    todo = []
    if corpus:
        todo.extend(
            (f"data/benchmark/{r['id']}.md", r["url"], r["sha256"])
            for r in read("data/manifest/mdn.json")
        )
    if names:
        for name in names:
            model = read("configs/models.json")[name]
            for file, sha in model["files"].items():
                todo.append(
                    (
                        f".models/{name}/{Path(file).name}",
                        f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{file}",
                        sha,
                    )
                )
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch_one, todo))


def corpus():
    assets(corpus=True)
    return [
        parse(p.name, p.read_bytes())
        for p in [
            Path(f"data/benchmark/{r['id']}.md") for r in read("data/manifest/mdn.json")
        ]
    ]
