from __future__ import annotations

import logging
from pathlib import Path

from . import agents
from .docstore import DocumentStore
from .embeddings import embed_texts
from .indexing import build_or_load_index, retrieve
from .traceability import load_trace, save_trace

log = logging.getLogger(__name__)


def run_workflow(
    *,
    change_request: str,
    docstore: DocumentStore,
    index_path: Path,
    trace_path: Path,
    chat_model: str,
    embed_model: str,
    topk: int,
    max_grade_rounds: int = 2,
    write_docs: bool = True,
) -> None:
    # ----------------------------
    # Step 1: Interpret the change
    # ----------------------------
    log.info("=== Step 1/6: Interpret change ===")
    change = agents.change_interpreter(change_request, model_id=chat_model)

    # Demo-friendly summary at INFO; full JSON at DEBUG
    log.info("Change: %s", change.summary)
    if change.keywords:
        log.info("Keywords: %s", ", ".join(change.keywords))
    if change.questions_for_human:
        log.info("Questions: %s", " | ".join(change.questions_for_human[:2]))
    log.debug("Change interpretation JSON:\n%s", change.model_dump_json(indent=2))

    # ----------------------------
    # Step 2: Retrieve evidence
    # ----------------------------
    log.info("=== Step 2/6: Retrieve evidence ===")
    chunks = build_or_load_index(docstore=docstore, index_path=index_path, embed_model=embed_model)

    q_emb = embed_texts(
        [change_request + "\n\nKeywords: " + ", ".join(change.keywords)],
        model_id=embed_model,
    )[0]
    retrieved = retrieve(chunks, q_emb, topk=topk)

    evidence = agents.evidence_pack(change, retrieved, model_id=chat_model)

    # IMPORTANT: do not dump the full evidence pack at INFO (often already streamed by libs)
    log.info("Evidence pack created (%d chars).", len(evidence))
    log.debug("Evidence pack:\n%s", evidence)

    # ----------------------------
    # Step 3: Impact analysis
    # ----------------------------
    log.info("=== Step 3/6: Impact analysis ===")
    trace_json = load_trace(trace_path)
    impacts = agents.impact_analysis(change, evidence, model_id=chat_model)

    # Demo-friendly impact summary at INFO; full JSON at DEBUG
    impacted_files: list[str] = []
    try:
        if getattr(impacts, "impacted_files", None):
            impacted_files = list(impacts.impacted_files)  # type: ignore[attr-defined]
        elif getattr(impacts, "impacts", None):
            for it in impacts.impacts:  # type: ignore[attr-defined]
                f = getattr(it, "file", None)
                if f:
                    impacted_files.append(f)
        impacted_files = sorted(set(impacted_files))
    except Exception:
        impacted_files = []

    if impacted_files:
        log.info("Impacted files (top): %s", ", ".join(impacted_files[:8]))
    else:
        log.info("Impacts identified (details in DEBUG).")

    log.debug("Impact analysis JSON:\n%s", impacts.model_dump_json(indent=2))

    # ----------------------------
    # Step 4: Propose patches
    # ----------------------------
    log.info("=== Step 4/6: Propose patches ===")
    patches = agents.patch_proposals(change, evidence, impacts, model_id=chat_model)

    log.info("Proposed patches: %d", len(patches.patches))

    # Demo-friendly patch summary (INFO)
    for p in patches.patches[:6]:
        old_snip = (p.old_excerpt or "").replace("\n", " ").strip()
        new_snip = (p.new_excerpt or "").replace("\n", " ").strip()
        if len(old_snip) > 80:
            old_snip = old_snip[:77] + "..."
        if len(new_snip) > 80:
            new_snip = new_snip[:77] + "..."
        log.info("  - %s: '%s' -> '%s'", p.file, old_snip, new_snip)

    log.debug("Patch set JSON:\n%s", patches.model_dump_json(indent=2))

    # ----------------------------
    # Step 5: Traceability update
    # ----------------------------
    log.info("=== Step 5/6: Update traceability ===")
    trace_upd = agents.traceability_update(trace_json, impacts, patches, model_id=chat_model)
    log.debug("Trace update JSON:\n%s", trace_upd.model_dump_json(indent=2))

    # ----------------------------
    # Step 6: Grade / self-check
    # ----------------------------
    log.info("=== Step 6/6: Grade ===")
    grade = agents.grader(change, evidence, impacts, patches, trace_upd, model_id=chat_model)

    for round_idx in range(max_grade_rounds + 1):
        verdict = grade.verdict.strip().upper()
        log.info("Grade (round %d): %s", round_idx, verdict)
        log.debug("Grade JSON (round %d):\n%s", round_idx, grade.model_dump_json(indent=2))

        if verdict == "PASS":
            break

        feedback = "\n".join(grade.suggested_fix + grade.missing).strip()
        evidence2 = evidence + "\n\nGRADER FEEDBACK TO ADDRESS:\n" + feedback

        impacts = agents.impact_analysis(change, evidence2, model_id=chat_model)
        patches = agents.patch_proposals(change, evidence2, impacts, model_id=chat_model)

        log.info("Revised patches: %d", len(patches.patches))
        for p in patches.patches[:6]:
            old_snip = (p.old_excerpt or "").replace("\n", " ").strip()
            new_snip = (p.new_excerpt or "").replace("\n", " ").strip()
            if len(old_snip) > 80:
                old_snip = old_snip[:77] + "..."
            if len(new_snip) > 80:
                new_snip = new_snip[:77] + "..."
            log.info("  - %s: '%s' -> '%s'", p.file, old_snip, new_snip)

        trace_upd = agents.traceability_update(trace_json, impacts, patches, model_id=chat_model)
        grade = agents.grader(change, evidence2, impacts, patches, trace_upd, model_id=chat_model)

    # ----------------------------
    # Writeback behavior
    # ----------------------------
    _apply_trace_adds(trace_json, trace_upd)

    if write_docs:
        save_trace(trace_path, trace_json)
        log.info("Traceability updated → %s", trace_path.resolve())
    else:
        log.info("Dry run: traceability not written")

    patch_tuples = [(p.file, p.old_excerpt, p.new_excerpt) for p in patches.patches]

    if write_docs:
        results = docstore.apply_patches(patch_tuples, strict=False)
        for f, status in results.items():
            log.info("Patch apply: %s -> %s", f, status)

        build_or_load_index(
            docstore=docstore,
            index_path=index_path,
            embed_model=embed_model,
            force_rebuild=True,
        )
        log.info("Index rebuilt → %s", index_path.resolve())
    else:
        log.info("Dry run: write_docs=False; not writing any docs")


def _apply_trace_adds(trace_json: dict, trace_upd: agents.TraceUpdate) -> None:
    if trace_upd.add_requirement_links:
        for item in trace_upd.add_requirement_links:
            req_id = item.id
            files = item.files
            if not req_id or not isinstance(files, list):
                continue
            trace_json.setdefault("requirements", {}).setdefault(req_id, [])
            for f in files:
                if {"file": f} not in trace_json["requirements"][req_id]:
                    trace_json["requirements"][req_id].append({"file": f})

    if trace_upd.add_interface_links:
        for item in trace_upd.add_interface_links:
            icd_id = item.id
            files = item.files
            if not icd_id or not isinstance(files, list):
                continue
            trace_json.setdefault("interfaces", {}).setdefault(icd_id, [])
            for f in files:
                if {"file": f} not in trace_json["interfaces"][icd_id]:
                    trace_json["interfaces"][icd_id].append({"file": f})
