"""Private state and media, outside every place the engine cleans or Git publishes.

Two roots, configured by environment:
  MUSIC_PRODUCER_STATE_DIR  plans, context snapshots, candidate records, decisions  (default ~/.music-watcher/producer/state)
  MUSIC_PRODUCER_MEDIA_DIR  imported audio, content-addressed, never overwritten     (default ~/.music-watcher/producer/media)

Both are refused if they overlap (either way round) the checkout, the engine's clone, its work_dir (cleared on every
run) or its state_dir. The engine resets its clone and cleans `engine/` and `taste/`, so a durable recording kept
inside any of them could be wiped.

Importing copies a file the person points at, from an allowed root, and never moves or deletes the original. A manual
import says nothing about a provider: `provider_execution_verified` and `cost_verified` are always false here.
Decisions come only from the configured owner (MUSIC_PRODUCER_OWNER). That is a prototype boundary, not proof of who
typed the command; a real collaborator needs a real authorisation mapping.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from .contracts import (CANDIDATE_SOURCES, DECISIONS, DECLARED_STATUS, ProducerError, canonical_hash, check_record,
                        record, sha256_bytes, sha256_file, write_json_atomic)

DEFAULT_STATE = "~/.music-watcher/producer/state"
DEFAULT_MEDIA = "~/.music-watcher/producer/media"
AUDIO_EXT = {".wav", ".flac", ".mp3", ".ogg", ".aif", ".aiff"}


def _overlaps(a: Path, b: Path) -> bool:
    return a == b or a.is_relative_to(b) or b.is_relative_to(a)


def engine_roots(repo: Path) -> list[Path]:
    """Every root the engine may reset or clean: its config's clone, work_dir and state_dir, plus their defaults."""
    from ..engine import config as engine_config
    roots = [repo]
    d = engine_config.Config(clone=repo)
    roots += [d.work_dir, d.state_dir]
    cfg_path = Path(os.path.expanduser(os.environ.get("ENGINE_CONFIG") or engine_config.DEFAULT_PATH))
    if cfg_path.is_file():  # without a config file, load() would read the current directory as the clone
        try:
            cfg = engine_config.load(cfg_path, require_drive=False)
            roots += [cfg.clone, cfg.work_dir, cfg.state_dir]
        except engine_config.ConfigError:
            raise ProducerError("root_invalid") from None
    return [Path(os.path.expanduser(str(r))).resolve() for r in roots]


@dataclass(frozen=True)
class ProducerRoots:
    state: Path
    media: Path

    @classmethod
    def from_env(cls, repo: Path) -> "ProducerRoots":
        state = Path(os.path.expanduser(os.environ.get("MUSIC_PRODUCER_STATE_DIR") or DEFAULT_STATE)).resolve()
        media = Path(os.path.expanduser(os.environ.get("MUSIC_PRODUCER_MEDIA_DIR") or DEFAULT_MEDIA)).resolve()
        return cls.checked(state, media, repo)

    @classmethod
    def checked(cls, state: Path, media: Path, repo: Path) -> "ProducerRoots":
        state, media = Path(state).resolve(), Path(media).resolve()
        if state == media:
            raise ProducerError("root_invalid")
        for mine in (state, media):
            for theirs in engine_roots(Path(repo).resolve()):
                if _overlaps(mine, theirs):
                    raise ProducerError("root_overlap")
        return cls(state, media)

    def ensure(self) -> None:
        for d in (self.state, self.media):
            d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- plans and snapshots in the private store

def save(roots: ProducerRoots, folder: str, rec_id: str, rec: dict) -> Path:
    roots.ensure()
    p = roots.state / folder / f"{rec_id}.json"
    write_json_atomic(p, rec)
    return p


def load(roots: ProducerRoots, folder: str, rec_id: str, kind: str, missing: str) -> dict:
    if not rec_id or "/" in rec_id or "\\" in rec_id or rec_id.startswith("."):
        raise ProducerError(missing)
    p = roots.state / folder / f"{rec_id}.json"
    if not p.is_file():
        raise ProducerError(missing)
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raise ProducerError(missing) from None
    return check_record(rec, kind, missing)


# ---------------------------------------------------------------- candidate import

def _media_info(path: Path) -> dict:
    import soundfile as sf
    try:
        info = sf.info(str(path))
    except Exception:
        raise ProducerError("media_unreadable") from None
    if info.frames <= 0 or info.samplerate <= 0:
        raise ProducerError("media_unreadable")
    return {"duration_s": round(info.frames / info.samplerate, 3), "channels": info.channels,
            "samplerate": info.samplerate, "format": info.format, "subtype": info.subtype}


def import_candidate(roots: ProducerRoots, file: Path, allowed_root: Path, plan: dict, op_id: str, source: str,
                     provenance: str, declared_status: str, provider_handle: str | None = None,
                     now: dt.datetime | None = None) -> dict:
    if source not in CANDIDATE_SOURCES:
        raise ProducerError("source_invalid")
    if declared_status not in DECLARED_STATUS:
        raise ProducerError("status_invalid")
    allowed = Path(allowed_root).resolve()
    real = Path(file).resolve()  # follows symlinks, so a link pointing out of the allowed root is caught here
    if not real.is_relative_to(allowed):
        raise ProducerError("path_outside_allowed_root")
    if not real.is_file():
        raise ProducerError("file_not_found")
    if real.suffix.lower() not in AUDIO_EXT:
        raise ProducerError("media_unreadable")
    for theirs in (roots.state, roots.media):
        if _overlaps(allowed, theirs):
            raise ProducerError("root_overlap")
    ops = {o["op_id"]: o for o in plan["operations"]} | {a["op_id"]: a for a in plan.get("alternatives") or []}
    if op_id not in ops:
        raise ProducerError("plan_invalid")
    media = _media_info(real)
    digest = sha256_file(real)
    roots.ensure()
    dest = roots.media / f"{digest}{real.suffix.lower()}"
    if not dest.exists():
        shutil.copy2(real, dest)  # a copy: the original stays where it was, untouched
    if sha256_file(dest) != digest:
        raise ProducerError("media_unreadable")
    cand_id = "cand-" + sha256_bytes(f"{digest}:{plan['plan_id']}:{op_id}".encode())[:16]
    rec = record(
        "CandidateAsset",
        imported_at=(now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds"),
        project=plan.get("project"), actor=plan["actor"],
        parent={"plan_id": plan["plan_id"], "plan_sha256": plan["plan_sha256"], "op_id": op_id,
                "parent_asset_sha256s": [s for s in [(plan.get("context") or {}).get("source_audio_sha256")] if s]},
        source=source, declared_provenance=str(provenance), declared_status=declared_status,
        dispatch="manual",  # this record came from a person's import, not from an executed provider call
        provider_execution_verified=False, cost_verified=False, actual_cost=None,
        preservation_class=ops[op_id].get("preservation_class"),
        media={"sha256": digest, "ext": real.suffix.lower(), "bytes": real.stat().st_size, **media},
        audition_state="auditionable",
        private={"provider_handle": provider_handle, "source_path": str(real), "media_path": str(dest)},
    )
    rec["candidate_id"] = cand_id
    rec["record_sha256"] = canonical_hash(rec)
    save(roots, "candidates", cand_id, rec)
    return rec


# ---------------------------------------------------------------- human decision

def record_decision(roots: ProducerRoots, candidate_id: str, decision: str, actor: str, why: str = "",
                    now: dt.datetime | None = None) -> dict:
    """Keep, reject or refine one candidate, for this project only. Never touches a taste brain."""
    owner = (os.environ.get("MUSIC_PRODUCER_OWNER") or "").strip().lower()
    if not owner:
        raise ProducerError("owner_not_configured")
    if actor != owner:
        raise ProducerError("actor_not_authorized")
    if decision not in DECISIONS:
        raise ProducerError("decision_invalid")
    if decision == "refine" and not why.strip():
        raise ProducerError("decision_invalid")
    cand = load(roots, "candidates", candidate_id, "CandidateAsset", "candidate_not_found")
    if cand["actor"] != actor:
        raise ProducerError("actor_not_authorized")
    rec = record(
        "AuditionDecision",
        decided_at=(now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds"),
        actor=actor, trusted_by="configured_owner", candidate_id=candidate_id,
        candidate_media_sha256=cand["media"]["sha256"], plan_id=cand["parent"]["plan_id"], decision=decision,
        why=why, scope="project",
        taste_effect="none",  # a selection is not a durable preference; that needs its owner's own claim decision
    )
    rec["decision_id"] = "dec-" + canonical_hash(rec)[:16]
    rec["record_sha256"] = canonical_hash(rec)
    save(roots, "decisions", rec["decision_id"], rec)
    return rec
