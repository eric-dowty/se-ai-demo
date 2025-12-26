from __future__ import annotations

import difflib


def unified_diff(old: str, new: str, filename: str) -> str:
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=f"{filename} (old)",
            tofile=f"{filename} (new)",
        )
    )
