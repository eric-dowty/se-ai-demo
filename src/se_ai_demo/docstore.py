from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from .io_utils import ensure_dir, read_text, write_text

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Document:
    name: str
    path: Path
    text: str


class DocumentStore:
    """
    Reads/writes program artifacts from a repo-local docs directory.
    """

    def __init__(self, source_dir: Path, working_dir: Path, write_back_target: str = "source"):
        self.source_dir = source_dir
        self.working_dir = working_dir
        self.write_back_target = write_back_target  # "source" | "working"

    def ensure_dirs(self) -> None:
        ensure_dir(self.source_dir)
        ensure_dir(self.working_dir)

    def target_dir(self) -> Path:
        return self.working_dir if self.write_back_target == "working" else self.source_dir

    def list_doc_paths(self) -> List[Path]:
        self.ensure_dirs()
        base = self.target_dir()
        return sorted(base.glob("*.txt"))

    def load_docs(self) -> List[Document]:
        docs: List[Document] = []
        for p in self.list_doc_paths():
            docs.append(Document(name=p.name, path=p, text=read_text(p)))
        return docs

    def read_doc_text(self, name: str) -> str:
        p = self.target_dir() / name
        return read_text(p)

    def write_doc_text(self, name: str, new_text: str) -> None:
        p = self.target_dir() / name
        write_text(p, new_text)

    def apply_patches(
        self,
        patches: Iterable[Tuple[str, str, str]],
        *,
        strict: bool = False,
    ) -> Dict[str, str]:
        """
        patches: (filename, old_excerpt, new_excerpt)

        strict=False:
          - missing file => SKIP
          - missing excerpt => SKIP
        strict=True:
          - raise on any mismatch
        """
        results: Dict[str, str] = {}
        for filename, old_ex, new_ex in patches:
            p = self.target_dir() / filename
            if not p.exists():
                msg = "SKIP: file not found"
                results[filename] = msg
                log.warning("%s: %s", filename, msg)
                if strict:
                    raise FileNotFoundError(str(p))
                continue

            current = read_text(p)
            if old_ex not in current:
                msg = "SKIP: old_excerpt not found"
                results[filename] = msg
                log.warning("%s: %s", filename, msg)
                if strict:
                    raise ValueError(f"old_excerpt not found in {filename}")
                continue

            updated = current.replace(old_ex, new_ex, 1)
            write_text(p, updated)
            results[filename] = "OK: written"
            log.info("%s: %s", filename, "written")

        return results
