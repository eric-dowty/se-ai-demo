from __future__ import annotations

import json
from typing import List

from pydantic import BaseModel, Field
from strands import Agent
from strands.models.openai import OpenAIModel

from .types import ChunkRecord


class ChangeInterpretation(BaseModel):
    summary: str
    changed_intent: List[str]
    likely_affected_dimensions: List[str]
    keywords: List[str]
    questions_for_human: List[str]


class ImpactItem(BaseModel):
    id: str = Field(description="e.g. TLR-001, ASSUMP-THERM-001, ICD-PE-003")
    type: str = Field(description="requirement|assumption|interface|verification|hazard|budget|other")
    file: str
    rationale: str
    confidence: str = Field(description="low|medium|high")


class ImpactAnalysis(BaseModel):
    impacts: List[ImpactItem]
    non_impacts: List[ImpactItem] = Field(description="Nearby things that likely do NOT change")
    key_risks: List[str]
    followups: List[str]


class PatchProposal(BaseModel):
    file: str
    old_excerpt: str
    new_excerpt: str
    intent: str
    risk: str = Field(description="low|medium|high")


class PatchSet(BaseModel):
    patches: List[PatchProposal]


class TraceLinkAdd(BaseModel):
    id: str
    files: List[str] = Field(default_factory=list)

    model_config = {"extra": "forbid"}  # important for OpenAI response_format schemas


class TraceUpdate(BaseModel):
    add_requirement_links: List[TraceLinkAdd] = Field(default_factory=list)
    add_interface_links: List[TraceLinkAdd] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)

    model_config = {"extra": "forbid"}


class GradeResult(BaseModel):
    verdict: str = Field(description="PASS or FAIL")
    reasons: List[str]
    missing: List[str]
    suggested_fix: List[str]


def _model(model_id: str) -> OpenAIModel:
    return OpenAIModel(model_id=model_id, params={"temperature": 0.2})


def _agent(system_prompt: str, model_id: str) -> Agent:
    return Agent(model=_model(model_id), system_prompt=system_prompt)


def change_interpreter(change_request: str, model_id: str) -> ChangeInterpretation:
    agent = _agent(
        system_prompt=(
            "You are a senior systems engineer.\n"
            "Interpret the change request.\n"
            "Do not propose solutions.\n"
            "Identify affected dimensions and good retrieval keywords."
        ),
        model_id=model_id,
    )
    return agent.structured_output(ChangeInterpretation, f"Change request:\n{change_request}")


def evidence_pack(change: ChangeInterpretation, retrieved_chunks: List[ChunkRecord], model_id: str) -> str:
    agent = _agent(
        system_prompt=(
            "You are an evidence curator.\n"
            "Create a concise evidence pack with citations like [file: <name>].\n"
            "Use only provided excerpts; keep it tight."
        ),
        model_id=model_id,
    )
    excerpts = []
    for c in retrieved_chunks:
        excerpts.append(f"[file: {c.file}]\n{c.text.strip()}\n")
    prompt = (
        f"Change interpretation:\n{change.model_dump_json(indent=2)}\n\n"
        f"Retrieved excerpts:\n\n{''.join(excerpts)}"
    )
    return str(agent(prompt))


def impact_analysis(change: ChangeInterpretation, evidence: str, model_id: str) -> ImpactAnalysis:
    agent = _agent(
        system_prompt=(
            "You are doing systems engineering impact analysis.\n"
            "Only claim impacts supported by evidence.\n"
            "If uncertain, mark confidence low and add followups."
        ),
        model_id=model_id,
    )
    prompt = (
        f"Change interpretation:\n{change.model_dump_json(indent=2)}\n\n"
        f"Evidence pack:\n{evidence}\n\n"
        "Return structured impact analysis."
    )
    return agent.structured_output(ImpactAnalysis, prompt)


def patch_proposals(change: ChangeInterpretation, evidence: str, impacts: ImpactAnalysis, model_id: str) -> PatchSet:
    agent = _agent(
        system_prompt=(
            "You propose minimal text patches to existing .txt artifacts.\n"
            "Return old_excerpt/new_excerpt pairs that are small but uniquely match.\n"
            "Do not invent new documents."
        ),
        model_id=model_id,
    )
    prompt = (
        f"Change interpretation:\n{change.model_dump_json(indent=2)}\n\n"
        f"Evidence pack:\n{evidence}\n\n"
        f"Impact analysis:\n{impacts.model_dump_json(indent=2)}\n\n"
        "Return a structured patch set."
    )
    return agent.structured_output(PatchSet, prompt)


def traceability_update(trace_json: dict, impacts: ImpactAnalysis, patches: PatchSet, model_id: str) -> TraceUpdate:
    agent = _agent(
        system_prompt=(
            "You maintain a traceability map between IDs and files.\n"
            "Suggest MINIMAL additions only when justified.\n"
            "Prefer adding links; do not delete."
        ),
        model_id=model_id,
    )
    prompt = (
        f"Current traceability.json:\n{json.dumps(trace_json, indent=2)}\n\n"
        f"Impact analysis:\n{impacts.model_dump_json(indent=2)}\n\n"
        f"Patch set:\n{patches.model_dump_json(indent=2)}\n\n"
        "Return structured trace update (adds only)."
    )
    return agent.structured_output(TraceUpdate, prompt)


def grader(
    change: ChangeInterpretation,
    evidence: str,
    impacts: ImpactAnalysis,
    patches: PatchSet,
    trace_update: TraceUpdate,
    model_id: str,
) -> GradeResult:
    agent = _agent(
        system_prompt=(
            "You are a strict reviewer.\n"
            "PASS only if outputs are supported by evidence and are internally consistent.\n"
            "If FAIL, list missing items and concrete fixes."
        ),
        model_id=model_id,
    )
    prompt = (
        f"Change interpretation:\n{change.model_dump_json(indent=2)}\n\n"
        f"Evidence pack:\n{evidence}\n\n"
        f"Impact analysis:\n{impacts.model_dump_json(indent=2)}\n\n"
        f"Patch set:\n{patches.model_dump_json(indent=2)}\n\n"
        f"Trace update:\n{trace_update.model_dump_json(indent=2)}\n\n"
        "Grade the work."
    )
    return agent.structured_output(GradeResult, prompt)
