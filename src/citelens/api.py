"""Optional single-worker private API. All request data is transient."""

import asyncio, base64, logging, json, time
from collections import deque
from datetime import date
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, ConfigDict, model_validator
from .documents import Library
from .chat import ask
from .settings import config
from .search import Index, chunks

app = FastAPI(title="CiteLens", version="0.1")
recent = deque()
inflight = set()
log = logging.getLogger("uvicorn.error")
MAX = 16 * 1024**2
TIMEOUT = 120


class Upload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200, pattern=r"^[^/\\\x00]+$")
    text: str | None = Field(default=None, max_length=800000)
    base64_data: str | None = Field(default=None, max_length=MAX)

    @model_validator(mode="after")
    def validate_payload(self):
        if (self.text is None) == (self.base64_data is None):
            raise ValueError("Specify exactly one content field")
        if self.text is not None and Path(self.name).suffix.lower() not in {
            ".txt",
            ".md",
            ".markdown",
        }:
            raise ValueError("Binary document needs base64")
        return self


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=500)
    documents: list[Upload] = Field(max_length=20)
    mode: Literal["bm25", "hybrid", "rerank"] = "hybrid"
    as_of: date | None = None
    structure: bool = False


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {"detail": "Invalid document or question fields."}, status_code=422
    )


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        now = time.monotonic()
        while recent and now - recent[0] >= 60:
            recent.popleft()
        if len(recent) >= 30:
            return JSONResponse({"detail": "Rate limit reached"}, 429)
        recent.append(now)
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 10 or int(size) > MAX:
            return JSONResponse(
                {"detail": "Provide up to 16 MiB with Content-Length"}, 413
            )
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "inference": "local"}


def run(body):
    lib = Library()
    for upload in body.documents:
        if upload.name in lib.files:
            raise ValueError("Duplicate filename")
        data = (
            upload.text.encode()
            if upload.text is not None
            else base64.b64decode(upload.base64_data, validate=True)
        )
        try:
            lib.put(upload.name, data)
        except Exception:
            raise ValueError("Unreadable upload") from None
    cfg = config()
    neural = body.mode != "bm25"
    cs = list(
        chunks(
            lib.unique(), cfg, "section" if body.structure else "fixed", neural=neural
        )
    )
    db = Index(cs, cfg, "e5" if neural else None) if cs else None
    return ask(db, body.question, body.mode, as_of=body.as_of)


@app.post("/ask")
async def endpoint(body: Question):
    if inflight:
        raise HTTPException(503, "Reader busy")
    start = time.monotonic()
    task = asyncio.create_task(asyncio.to_thread(run, body))
    inflight.add(task)

    def finish(future):
        inflight.discard(future)
        if not future.cancelled():
            future.exception()

    task.add_done_callback(finish)
    try:
        result = await asyncio.wait_for(asyncio.shield(task), TIMEOUT)
        log.info(
            json.dumps(
                {
                    "event": "ask",
                    "mode": body.mode,
                    "count": len(body.documents),
                    "ms": round((time.monotonic() - start) * 1000),
                }
            )
        )
        return result
    except asyncio.TimeoutError:
        raise HTTPException(504, "Reader timed out") from None
    except ValueError:
        raise HTTPException(422, "Invalid document, date or question") from None
    except Exception:
        raise HTTPException(503, "Reader unavailable") from None
