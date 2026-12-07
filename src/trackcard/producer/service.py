"""The few calls the CLI and the MCP server share, so both routes run the same code."""
from __future__ import annotations

from pathlib import Path

from . import assets, context, planner, policy
from .contracts import ProducerError, project


def read_context(repo: Path, actor: str, project_slug: str | None, *, resolver=None,
                 source_audio_sha256: str | None = None) -> dict:
    return context.snapshot(repo, actor, project_slug, resolver=resolver, source_audio_sha256=source_audio_sha256)


def prepare_plan(repo: Path, intent: object, *, resolver=None, roots: assets.ProducerRoots | None = None) -> dict:
    """Snapshot, plan, save both privately, and return the safe projection with the dispatch verdict."""
    if not isinstance(intent, dict):
        raise ProducerError("intent_invalid")
    roots = roots or assets.ProducerRoots.from_env(repo)
    snap = context.snapshot(repo, intent.get("actor"), intent.get("project"), resolver=resolver,
                            source_audio_sha256=intent.get("source_asset_sha256"))
    plan = planner.prepare(intent, snap)
    assets.save(roots, "contexts", snap["snapshot_id"], snap)
    assets.save(roots, "plans", plan["plan_id"], plan)
    return {"plan": project(plan), "verdict": policy.verdict(plan)}


def check_plan(repo: Path, plan_id: str, *, resolver=None, roots: assets.ProducerRoots | None = None) -> dict:
    roots = roots or assets.ProducerRoots.from_env(repo)
    plan = assets.load(roots, "plans", plan_id, "ProductionPlan", "plan_not_found")
    snap = context.snapshot(repo, plan["actor"], plan.get("project"), resolver=resolver,
                            source_audio_sha256=(plan.get("context") or {}).get("source_audio_sha256"))
    fresh = policy.revalidate(plan, snap)
    v = policy.verdict(plan)
    if not fresh["valid"]:
        v = dict(v, dispatchable=False, reasons=sorted(set(v["reasons"]) | {"plan_invalidated"}))
    return {"plan_id": plan_id, "revalidation": fresh, "verdict": v}


def context_view(repo: Path, actor: str, project_slug: str | None, *, resolver=None) -> dict:
    """What a person or a tool is shown: the safe snapshot, plus where the battle test stands and what to run next.
    The battle test is shown beside the snapshot, never inside it, so it never changes a plan's hashes."""
    from . import trials

    return {**project(read_context(repo, actor, project_slug, resolver=resolver)),
            "battle_test": trials.guide(repo)}
