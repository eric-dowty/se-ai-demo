from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict

from .io_utils import ensure_dir, write_text

log = logging.getLogger(__name__)


_DEFAULT_TRACE: Dict[str, Any] = {
    "requirements": {
        "TLR-001": [{"file": "00_CONOPS.txt"}, {"file": "30_VerificationPlan.txt"}],
        "TLR-010": [{"file": "00_CONOPS.txt"}],
        "TLR-020": [
            {"file": "11_Subsystem_ElectricalPower.txt"},
            {"file": "20_ICD_Propulsion_EPS.txt"},
            {"file": "30_VerificationPlan.txt"},
            {"file": "32_Budgets_PowerThermal.txt"},
        ],
        "TLR-021": [
            {"file": "11_Subsystem_ElectricalPower.txt"},
            {"file": "21_ICD_EPS_Avionics.txt"},
            {"file": "22_ICD_EPS_FlightControls.txt"},
            {"file": "30_VerificationPlan.txt"},
        ],
        "TLR-040": [{"file": "14_Subsystem_Thermal.txt"}, {"file": "32_Budgets_PowerThermal.txt"}],
    },
    "interfaces": {
        "ICD-PE-003": [
            {"file": "20_ICD_Propulsion_EPS.txt"},
            {"file": "10_Subsystem_Propulsion.txt"},
            {"file": "14_Subsystem_Thermal.txt"},
        ]
    },
}


def init_docs(docs_source_dir: Path, docs_working_dir: Path, trace_path: Path) -> None:
    """
    Bootstrap/validate repository layout.

    Intent:
    - Docs are real files committed under docs/source/*.txt
    - This command ensures directories exist and creates traceability.json if missing.
    """
    ensure_dir(docs_source_dir)
    ensure_dir(docs_working_dir)

    # sanity: docs should exist
    txts = sorted(docs_source_dir.glob("*.txt"))
    if not txts:
        log.warning("No docs found in %s. (This repo zip includes sample docs.)", docs_source_dir)

    if not trace_path.exists():
        write_text(trace_path, json.dumps(_DEFAULT_TRACE, indent=2))
        log.info("Created traceability → %s", trace_path)
    else:
        log.info("Traceability exists → %s", trace_path)
