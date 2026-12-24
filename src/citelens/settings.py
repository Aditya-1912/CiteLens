import json
import os
import tempfile
from hashlib import sha256
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    size: int = Field(ge=32, le=512)
    overlap: float = Field(ge=0, le=0.5)
    minimum: int = Field(ge=1, le=512)
    threshold: float = Field(ge=-1, le=1)
    candidates: int = Field(ge=1, le=100)
    rerank: int = Field(ge=1, le=50)
    passages: int = Field(ge=1, le=10)
    budget: int = Field(ge=64, le=4096)
    seed: int


def config(**overrides):
    return Settings(
        **(yaml.safe_load(Path("configs/default.yaml").read_text()) | overrides)
    )


def digest(data):
    return sha256(
        data if isinstance(data, bytes) else json.dumps(data, sort_keys=True).encode()
    ).hexdigest()


def atomic(path, data):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data if isinstance(data, bytes) else data.encode())
    os.replace(f.name, path)


def save(path, data):
    atomic(path, json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def read(path):
    return json.loads(Path(path).read_text())
