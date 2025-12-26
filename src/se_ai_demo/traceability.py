from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from .io_utils import read_text, write_text


def load_trace(trace_path: Path) -> Dict[str, Any]:
    if not trace_path.exists():
        return {"requirements": {}, "interfaces": {}}
    return json.loads(read_text(trace_path))


def save_trace(trace_path: Path, trace: Dict[str, Any]) -> None:
    write_text(trace_path, json.dumps(trace, indent=2))
