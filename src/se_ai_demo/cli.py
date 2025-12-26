from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .config import default_config
from .corpus import init_docs
from .docstore import DocumentStore
from .logging_utils import setup_logging


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="se-ai-demo", description="Systems Engineering AI demo (Strands)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init-docs", help="Validate docs dirs and create data/traceability.json if missing")

    r = sub.add_parser("run", help="Run the multi-agent workflow and write patches back to docs")
    r.add_argument("--change", required=True, help="Change request text")
    r.add_argument("--topk", type=int, default=18, help="Retriever top-k")
    r.add_argument("--dry-run", action="store_true", help="Do not write doc changes back")
    r.add_argument("--write-target", choices=["source", "working"], default=None, help="Write back to source/working")
    r.add_argument("--log-level", default="INFO", help="DEBUG|INFO|WARNING|ERROR")

    return p


def main() -> int:
    args = build_parser().parse_args()
    setup_logging(getattr(args, "log_level", "INFO"))
    log = logging.getLogger(__name__)

    root = Path.cwd()
    cfg = default_config(root)

    write_target = args.write_target if getattr(args, "write_target", None) else cfg.write_back_target

    docstore = DocumentStore(
        source_dir=cfg.docs_source_dir,
        working_dir=cfg.docs_working_dir,
        write_back_target=write_target,
    )
    docstore.ensure_dirs()

    # Ensure data dir exists
    cfg.index_path.parent.mkdir(parents=True, exist_ok=True)

    if args.cmd == "init-docs":
        init_docs(cfg.docs_source_dir, cfg.docs_working_dir, cfg.trace_path)
        log.info("Docs dirs ok → %s (target=%s)", cfg.docs_source_dir.parent.resolve(), write_target)
        log.info("Traceability → %s", cfg.trace_path.resolve())
        return 0

    if args.cmd == "run":
        # Lazy import to avoid pulling in workflow/LLM deps when running init-docs
        from .workflow import run_workflow

        run_workflow(
            change_request=args.change,
            docstore=docstore,
            index_path=cfg.index_path,
            trace_path=cfg.trace_path,
            chat_model=cfg.chat_model,
            embed_model=cfg.embed_model,
            topk=args.topk,
            write_docs=not args.dry_run,
        )
        return 0

    raise RuntimeError("unreachable")
