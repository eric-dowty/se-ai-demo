from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class ChunkRecord:
    chunk_id: str
    file: str
    text: str
    embedding: List[float]
