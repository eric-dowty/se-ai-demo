from __future__ import annotations

import dataclasses
import json
import logging
import re
from pathlib import Path
from typing import List, Tuple

import numpy as np

from .docstore import DocumentStore
from .io_utils import read_text, sha1, write_text
from .types import ChunkRecord
from .embeddings import embed_texts

log = logging.getLogger(__name__)


def cosine_sim(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b))


def norm(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v if n == 0 else (v / n)


def chunk_text(txt: str, max_chars: int = 2200, overlap: int = 200) -> List[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", txt) if p.strip()]
    chunks: List[str] = []
    buf = ""

    def flush(s: str) -> None:
        s = s.strip()
        if not s:
            return
        if len(s) <= max_chars:
            chunks.append(s)
            return
        i = 0
        while i < len(s):
            chunks.append(s[i : i + max_chars])
            i += max_chars - overlap

    for p in paras:
        if len(buf) + len(p) + 2 <= max_chars:
            buf = (buf + "\n\n" + p).strip()
        else:
            flush(buf)
            buf = p
    flush(buf)
    return chunks


def build_or_load_index(
    docstore: DocumentStore,
    index_path: Path,
    embed_model: str,
    force_rebuild: bool = False,
) -> List[ChunkRecord]:
    if index_path.exists() and not force_rebuild:
        payload = json.loads(read_text(index_path))
        chunks = [ChunkRecord(**r) for r in payload["chunks"]]
        log.info("Loaded index (%d chunks) from %s", len(chunks), index_path)
        return chunks

    docs = docstore.load_docs()
    if not docs:
        raise RuntimeError("No docs found. Ensure docs/source/*.txt exists.")

    to_embed: List[str] = []
    meta: List[Tuple[str, str, str]] = []  # (chunk_id, file, text)

    for d in docs:
        for chunk in chunk_text(d.text):
            chunk_id = sha1(f"{d.name}:{chunk[:200]}")
            meta.append((chunk_id, d.name, chunk))
            to_embed.append(chunk)

    embeddings = embed_texts(texts=to_embed, model_id=embed_model)

    chunks: List[ChunkRecord] = []
    for (chunk_id, file, text), emb in zip(meta, embeddings):
        chunks.append(ChunkRecord(chunk_id=chunk_id, file=file, text=text, embedding=emb))

    write_text(index_path, json.dumps({"chunks": [dataclasses.asdict(c) for c in chunks]}, indent=2))
    log.info("Built index (%d chunks) → %s", len(chunks), index_path)
    return chunks


def retrieve(chunks: List[ChunkRecord], query_emb: List[float], topk: int) -> List[ChunkRecord]:
    q = norm(np.array(query_emb, dtype=np.float32))
    scored: List[Tuple[float, ChunkRecord]] = []
    for c in chunks:
        v = norm(np.array(c.embedding, dtype=np.float32))
        scored.append((cosine_sim(q, v), c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:topk]]
