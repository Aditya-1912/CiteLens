"""Frozen, local inference. Only public model objects are shared."""

from functools import lru_cache

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from .assets import assets


@lru_cache(maxsize=4)
def model(name):
    assets((name,))
    tok = Tokenizer.from_file(f".models/{name}/tokenizer.json")
    tok.no_truncation()
    tok.no_padding()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(
        f".models/{name}/model_quantized.onnx", opts, providers=["CPUExecutionProvider"]
    )
    return tok, session


def encode(key, text, other=None, special=True):
    return model(key)[0].encode(text, other, add_special_tokens=special)


def predict(key, encodings):
    tok, session = model(key)
    width = max(map(len, encodings))
    if width > (384 if key == "qa" else 512):
        raise ValueError("Model context exceeded.")
    pad = tok.token_to_id("<pad>" if key == "qa" else "[PAD]")

    def batch(attr, value=0):
        return np.asarray(
            [getattr(e, attr) + [value] * (width - len(e)) for e in encodings],
            dtype=np.int64,
        )

    data = {
        "input_ids": batch("ids", pad),
        "attention_mask": batch("attention_mask"),
        "token_type_ids": batch("type_ids"),
    }
    return session.run(
        None, {x.name: data[x.name] for x in session.get_inputs()}
    ), data["attention_mask"]


def prefix(name, query):
    if name == "e5":
        return "query: " if query else "passage: "
    return "Represent this sentence for searching relevant passages: " if query else ""


def embed(name, texts, query=False):
    out = []
    for i in range(0, len(texts), 8):
        enc = [encode(name, prefix(name, query) + s) for s in texts[i : i + 8]]
        (hidden,), mask = predict(name, enc)
        vec = (
            hidden[:, 0]
            if name == "bge"
            else (hidden * mask[:, :, None]).sum(1) / mask.sum(1)[:, None]
        )
        if vec.shape[1] != 384:
            raise ValueError("Embedding width changed")
        out.extend(vec / np.linalg.norm(vec, axis=1, keepdims=True))
    return np.asarray(out, dtype="float32")


def windows(key, q, text, limit):
    """Pair windows with overlap, returning original character offsets."""
    room = limit - len(encode(key, q, " "))
    if room < 32:
        raise ValueError("Please shorten the question.")
    offsets = encode(key, text, special=False).offsets
    start = 0
    while start < len(offsets):
        end = min(start + room, len(offsets))
        a = offsets[start][0]
        while True:
            b = offsets[end - 1][1]
            pair = encode(key, q, text[a:b])
            if len(pair) <= limit:
                break
            end -= 1
        yield a, pair
        if end == len(offsets):
            break
        start = max(start + 1, end - 24)


def cross_scores(q, cs):
    pairs = [
        (i, e) for i, c in enumerate(cs) for _, e in windows("cross", q, c.text, 512)
    ]
    scores = np.full(len(cs), -np.inf)
    for i in range(0, len(pairs), 8):
        batch = pairs[i : i + 8]
        (logits,), _ = predict("cross", [e for _, e in batch])
        for (j, _), s in zip(batch, logits[:, 0]):
            scores[j] = max(scores[j], s)
    return scores
