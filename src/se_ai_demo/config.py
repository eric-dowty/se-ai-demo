from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    docs_source_dir: Path
    docs_working_dir: Path

    index_path: Path
    trace_path: Path

    write_back_target: str = "source"  # "source" or "working"

    chat_model: str = "gpt-4o-mini"
    embed_model: str = "text-embedding-3-small"


def default_config(root: Path) -> AppConfig:
    docs = root / "docs"
    data = root / "data"
    return AppConfig(
        docs_source_dir=docs / "source",
        docs_working_dir=docs / "working",
        index_path=data / "index.json",
        trace_path=data / "traceability.json",
        write_back_target="source",
    )
