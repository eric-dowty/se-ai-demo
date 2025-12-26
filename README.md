# se-ai-demo

A small “AI in Systems Engineering” demo using **Strands Agents**.

What it does:
- Stores “program artifacts” as plain `.txt` docs under `docs/source/`
- Ingests docs programmatically via a `DocumentStore`
- Builds a local embedding index (cosine retrieval)
- Runs a multi-step agent workflow:
  1) Change interpretation (structured)
  2) Evidence pack (text w/ file citations)
  3) Impact analysis (structured)
  4) Patch proposals (structured)
  5) Traceability update (structured “adds only”)
  6) Grader loop (PASS/FAIL + feedback)
- Applies patches and **writes the updated docs back** to disk

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## API key

```bash
export OPENAI_API_KEY="..."
```

## Docs

The repo includes a sample corpus in `docs/source/*.txt`.

You can validate/initialize supporting files:

```bash
se-ai-demo init-docs
```

This will ensure:
- `docs/source/` and `docs/working/` exist
- `data/traceability.json` exists (created if missing)

## Run the workflow

```bash
se-ai-demo run --change "Increase mission endurance from 4.0 hours to 4.5 hours." --topk 18
```

### Dry run (no file writes)

```bash
se-ai-demo run --change "..." --dry-run
```

### Write to working dir (leave source pristine)

```bash
se-ai-demo run --change "..." --write-target working
```

## Logging

Logs go to stdout via Python `logging`.
Use `--log-level DEBUG` if you want more detail.

## Design Philosophy

This repository is built around a specific idea:  
**systems engineering can evolve from static documentation into a living, self-checking system.**

If you want to understand the thinking behind this approach — why it exists, what problem it addresses, and how to reason about it — see:

**[Design Philosophy: From Static Documentation to Living System Intelligence](docs/design-philosophy.md)**
