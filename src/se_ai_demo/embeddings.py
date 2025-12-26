from __future__ import annotations

from typing import List
from openai import OpenAI


def embed_texts(texts: List[str], model_id: str) -> List[List[float]]:
    client = OpenAI()
    out: List[List[float]] = []
    B = 64
    for i in range(0, len(texts), B):
        batch = texts[i : i + B]
        resp = client.embeddings.create(model=model_id, input=batch)
        out.extend([d.embedding for d in resp.data])
    return out
