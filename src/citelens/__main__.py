import argparse
import json
from pathlib import Path
from .settings import config, read
from .assets import assets, corpus
from .documents import parse
from .search import chunks, Index
from .answers import ask
from .evidence import questions
from .study import develop
from .experiment import calibrate, evaluate
from .report import report
from .artifacts import verify, seal, export, import_run


def main():
    parser = argparse.ArgumentParser(
        description="Local English document QA and public MDN study"
    )
    parser.add_argument(
        "command",
        choices=[
            "fetch",
            "models",
            "verify-corpus",
            "index",
            "ask",
            "smoke",
            "dev",
            "test",
            "report",
            "verify",
            "export",
            "import",
        ],
    )
    parser.add_argument("value", nargs="?")
    parser.add_argument("--raw", action="store_true")
    parser.add_argument(
        "--mode", choices=["bm25", "hybrid", "rerank"], default="hybrid"
    )
    parser.add_argument("--size", type=int, default=256)
    args = parser.parse_args()
    command = args.command
    root = Path("results")
    if command == "fetch":
        assets(corpus=True)
    elif command == "models":
        assets(read("configs/models.json"))
    elif command == "verify-corpus":
        print(len(questions(corpus())), "question records verified")
    elif command == "dev":
        develop()
        calibrate()
    elif command in ("test", "report"):
        if command == "test":
            evaluate()
        print(report()["intervals"]["rerank-bm25"]["R5"])
        seal(root)
    elif command == "verify":
        verify()
    elif command == "export":
        export(Path(args.value or ".local/results.zip"))
    elif command == "import":
        print(import_run(Path(args.value or ".local/results.zip")))
    else:
        if args.raw:
            docs = [
                parse(p.name, p.read_bytes())
                for p in sorted(Path("data/raw").glob("*"))
                if p.is_file()
                and p.suffix.lower() in {".pdf", ".txt", ".docx", ".md", ".markdown"}
            ]
        else:
            docs = corpus()
        if not docs:
            parser.error("Add documents under data/raw first.")
        cfg = config(size=args.size)
        smoke = command == "smoke"
        cs = list(chunks(docs, cfg, neural=not smoke))
        db = Index(cs, cfg, None if smoke or args.mode == "bm25" else "e5")
        print(len(docs), "documents,", len(cs), "passages")
        if smoke:
            hits, _ = db.search("rate limiting requests", "bm25")
            c = hits[0][0]
            print(c.doc.name, c.doc.location(c.start, c.end), c.text[:800])
        if command == "ask":
            if not args.value:
                parser.error("Supply a question")
            t = (
                read(root / "freeze.json")["threshold"]
                if (root / "freeze.json").exists()
                else 0
            )
            print(json.dumps(ask(db, args.value, args.mode, t), indent=2))
    print(command, "OK")


if __name__ == "__main__":
    main()
