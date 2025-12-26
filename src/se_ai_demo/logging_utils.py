from __future__ import annotations

import logging
import sys
from typing import Optional


def setup_logging(level: str = "INFO") -> None:
    """
    Configure a clean, stdout-only logger for CLI use.
    Suppresses noisy third-party libraries.
    Idempotent: safe to call multiple times.
    """
    root = logging.getLogger()

    if root.handlers:
        root.setLevel(_parse_level(level))
        _silence_third_party()
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )

    root.addHandler(handler)
    root.setLevel(_parse_level(level))

    _silence_third_party()


def _silence_third_party() -> None:
    """
    Reduce log noise from dependencies so demo output stays readable.
    """
    noisy_loggers = [
        "httpx",
        "openai",
        "strands",
        "strands.telemetry",
        "asyncio",
    ]

    for name in noisy_loggers:
        logging.getLogger(name).setLevel(logging.WARNING)


def _parse_level(level: Optional[str]) -> int:
    if not level:
        return logging.INFO
    lvl = level.strip().upper()
    return getattr(logging, lvl, logging.INFO)
