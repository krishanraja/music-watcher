"""Freeze what a plan stands on: the source revision, the v1 brief, its card, and one person's accepted rules.

Nothing here fetches, pulls or publishes. The source revision comes from an injectable resolver: tests pass a fixture,
a future host can pass a pinned and verified branch revision, and the default reads the local checkout as it is.
`read_brief` in the MCP server reads the local checkout too, never the latest `engine/updates` PR, so the snapshot
records which commit it read.

Rules come only from accepted claims (claims.jsonl, status "accepted", frozen hash intact). APPROVED.md is hashed so a
plan can notice a change, but its text is never parsed for rules: it also carries proposals that are still pending.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .. import brain as brainmod
from .contracts import (ACTORS, BRIEF_V1_FIELDS, ProducerError, canonical_hash, record, sha256_bytes, sha256_file)

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
BRAINS = {"krish": Path("taste"), "calvin": Path("taste/calvin")}
BEATS_PER_BAR_ASSUMED = 4  # the engine counts bars in 4/4; kept visible so nobody mistakes it for a measured meter


@dataclass(frozen=True)
class SourceRevision:
    commit: str
    branch: str | None
    dirty: bool | None
    resolver: str


class SnapshotResolver(Protocol):
    def resolve(self, repo: Path) -> SourceRevision: ...


class CheckoutResolver:
    """The local checkout as it stands. Reads only: no fetch, no pull, no checkout."""

    def resolve(self, repo: Path) -> SourceRevision:
        def git(*args: str) -> str:
            out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=20)
            if out.returncode != 0:
                raise ProducerError("source_revision_unavailable")
            return out.stdout.strip()

        try:
            commit = git("rev-parse", "HEAD")
            branch = git("rev-parse", "--abbrev-ref", "HEAD")
            dirty = bool(git("status", "--porcelain", "--", "engine", "taste"))
        except (OSError, subprocess.SubprocessError):
            raise ProducerError("source_revision_unavailable") from None
        return SourceRevision(commit=commit, branch=branch, dirty=dirty, resolver="local_checkout")


@dataclass(frozen=True)
class FixtureResolver:
    commit: str = "0" * 40
    branch: str | None = "fixture"
    dirty: bool | None = False

    def resolve(self, repo: Path) -> SourceRevision:
        return SourceRevision(commit=self.commit, branch=self.branch, dirty=self.dirty, resolver="fixture")


# ---------------------------------------------------------------- brief

def load_brief(repo: Path, project: str) -> tuple[dict, str, str]:
    """(brief, sha256, repo-relative path). Missing or invalid JSON is an error, never an empty brief."""
    if not SLUG.match(project or ""):
        raise ProducerError("project_invalid")
    rel = Path("engine/productions") / project / "brief.json"
    path = (repo / rel).resolve()
    if not path.is_relative_to(repo.resolve()) or not path.is_file():
        raise ProducerError("brief_unavailable")
    raw = path.read_bytes()
    try:
        brief = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ProducerError("brief_invalid") from None
    validate_brief_v1(brief)
    return brief, sha256_bytes(raw), rel.as_posix()


def validate_brief_v1(brief: object) -> None:
    if not isinstance(brief, dict) or set(brief) != BRIEF_V1_FIELDS or brief.get("schema_version") != 1:
        raise ProducerError("brief_invalid")
    ctx = brief.get("context")
    if not isinstance(ctx, dict) or not isinstance(ctx.get("tempo"), dict) or not isinstance(ctx.get("key"), dict):
        raise ProducerError("brief_invalid")
    if not isinstance(brief.get("gaps"), list):
        raise ProducerError("brief_invalid")


def musical_context(brief: dict) -> dict:
    """What the brief measured, uncertainty included. Nothing is filled in that the brief left empty."""
    ctx = brief["context"]
    tempo, key = ctx.get("tempo") or {}, ctx.get("key") or {}
    return {
        "as_of_bounce_date": brief.get("as_of"),  # the bounce's date, not when the brief was written or published
        "latest_version": brief.get("latest_version"),
        "tempo": {"bpm": tempo.get("bpm"), "measured_bpm": tempo.get("measured_bpm"), "source": tempo.get("source"),
                  "confidence": tempo.get("confidence")},
        "beats_per_bar_assumed": BEATS_PER_BAR_ASSUMED,
        "bar1_s": ctx.get("bar1_s"),
        "key": {"name": key.get("name"), "camelot": key.get("camelot"), "source": key.get("source"),
                "confidence": key.get("confidence"), "alternative": key.get("alternative")},
        "duration_s": ctx.get("duration_s"),
        "sections": ctx.get("sections") or [],
        "section_labels_are_estimates": bool(ctx.get("label_is_fallback", True)),
        "drops": ctx.get("drops"),  # None means not measured (no stems), never "no drop"
        "stems_measured": brief.get("gaps_partial") is None,
        "gaps_partial": brief.get("gaps_partial"),
    }


# ---------------------------------------------------------------- accepted taste

def brain_dir(repo: Path, actor: str) -> Path:
    if actor not in ACTORS:
        raise ProducerError("actor_unknown")
    return repo / BRAINS[actor]


def accepted_claims(repo: Path, actor: str) -> dict:
    """This person's accepted rules only, each re-verified against its frozen hash, with what they were read from."""
    d = brain_dir(repo, actor)
    try:
        b = brainmod.load(d)
    except (OSError, json.JSONDecodeError, KeyError):
        raise ProducerError("brain_unavailable") from None
    claims = []
    for c in b.claims:
        if c.get("status") != "accepted":
            continue
        try:
            if brainmod._hash(c) != c.get("frozen_sha256"):
                raise ProducerError("claim_tampered")
        except KeyError:
            raise ProducerError("brain_invalid") from None
        claims.append({"claim_id": c["id"], "owner": actor, "decider": brainmod.decider(b), "dim": c["dim"],
                       "slug": c["slug"], "polarity": c["polarity"], "text": c["text"],
                       "claim_sha256": c["frozen_sha256"], "decided_on": c.get("decided_on")})
    approved = d / "APPROVED.md"
    claims_file = d / "brain" / "claims.jsonl"
    return {
        "owner": actor,
        "decider": brainmod.decider(b),
        "brain": BRAINS[actor].as_posix(),
        "approved_md_sha256": sha256_file(approved) if approved.is_file() else None,
        "claims_jsonl_sha256": sha256_file(claims_file) if claims_file.is_file() else None,
        "accepted": claims,
        "accepted_sha256": canonical_hash([c["claim_sha256"] for c in claims]),
        "pending_excluded": sum(1 for c in b.claims if c.get("status") == "proposed"),
    }


# ---------------------------------------------------------------- snapshot

def snapshot(repo: Path, actor: str, project: str | None = None, *, resolver: SnapshotResolver | None = None,
             source_audio_sha256: str | None = None, now: dt.datetime | None = None) -> dict:
    """A ContextSnapshot. With a project, its brief is required; without one (a new idea), there is no brief."""
    repo = Path(repo).resolve()
    rev = (resolver or CheckoutResolver()).resolve(repo)
    taste = accepted_claims(repo, actor)
    missing: list[str] = []
    brief_ref = card_ref = musical = None
    gaps: list = []
    if project is not None:
        brief, brief_sha, brief_rel = load_brief(repo, project)
        brief_ref = {"path": brief_rel, "sha256": brief_sha, "schema_version": 1}
        musical = musical_context(brief)
        gaps = [{"index": i, "layer": g.get("layer"), "bars": g.get("bars"), "bar_ranges": g.get("bar_ranges"),
                 "splice": g.get("splice")} for i, g in enumerate(brief.get("gaps") or [])]
        card_rel = str(brief.get("source_card") or "")
        card_path = (repo / card_rel).resolve()
        if card_rel and card_path.is_relative_to(repo) and card_path.is_file():
            card_ref = {"path": card_rel, "sha256": sha256_file(card_path)}
        else:
            missing.append("card_unavailable")
        if musical["tempo"]["bpm"] is None:
            missing.append("tempo_unavailable")
        if musical["key"]["name"] is None:
            missing.append("key_unavailable")
        if not musical["stems_measured"]:
            missing.append("stems_unavailable")
    else:
        missing.append("no_brief_new_idea")
    if not taste["accepted"]:
        missing.append("no_accepted_rules")
    snap = record(
        "ContextSnapshot",
        created_at=(now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds"),
        source={"commit": rev.commit, "branch": rev.branch, "dirty": rev.dirty, "resolver": rev.resolver},
        project=project, actor=actor, brief=brief_ref, card=card_ref, source_audio_sha256=source_audio_sha256,
        musical=musical, gaps=gaps, taste=taste, missing=missing,
    )
    snap["snapshot_sha256"] = canonical_hash(snap)
    snap["snapshot_id"] = "ctx-" + snap["snapshot_sha256"][:16]
    return snap
