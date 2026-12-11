"""Versioned records for the private producer, and the rules every record follows.

Each record is a plain JSON object with `kind`, `schema_version` and a stable id. Semantic hashes bind what a record
means, never when it was written: `canonical_hash` drops incidental timestamps and the record's own hash fields.
The v1 brief (engine/productions/<slug>/brief.json) is read, never changed: a plan references it by hash.

Errors carry a fixed code from ERROR_CODES and nothing else, so a caller can show them without leaking a path, an id
or an exception's text.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1

# The exact top-level fields of a v1 brief (src/trackcard/engine/brief.py project_brief, tests/test_engine_run.py).
BRIEF_V1_FIELDS = frozenset({
    "schema_version", "project", "as_of", "latest_version", "source_card", "trackcard_version", "context", "gaps",
    "gaps_partial", "changes", "rules", "references", "versions",
})

ACTORS = ("krish", "calvin")

PLAN_STATES = ("prepared_blocked", "prepared_read_only", "prepared_ready_for_approval", "invalidated")

# Three different promises (architecture section 12.3). A prompt to a generator can only ever reach the second.
PRESERVATION = ("original_file_retained", "reinterpretation_allowed", "exact_source_audio_retained")

# What an operation does outside this machine.
SIDE_EFFECTS = ("read_free", "upload_private_audio", "account_write", "spend", "public")

INTENT_KINDS = ("develop_idea_audio", "develop_idea_midi", "edit_section", "find_layer", "evaluate", "create_song",
                "create_sound")

CANDIDATE_SOURCES = ("manual", "suno", "splice", "soundverse")
DECLARED_STATUS = ("preview", "full", "stem", "unknown")
DECISIONS = ("keep", "reject", "refine")

ERROR_CODES = frozenset({
    "actor_unknown", "brain_unavailable", "brain_invalid", "claim_tampered",
    "brief_unavailable", "brief_invalid", "project_invalid",
    "intent_invalid", "intent_kind_unknown", "too_many_treatments", "too_many_candidates",
    "range_invalid", "grid_unavailable", "gap_unavailable",
    "plan_not_found", "plan_invalid", "candidate_not_found",
    "root_overlap", "root_invalid", "path_outside_allowed_root", "file_not_found", "media_unreadable",
    "source_invalid", "status_invalid", "decision_invalid",
    "owner_not_configured", "actor_not_authorized",
    "trial_unknown", "verdict_invalid", "measure_unknown", "private_value_in_record", "region_invalid",
    "request_conflict", "value_out_of_range", "rule_not_accepted",
    "source_revision_unavailable", "unexpected_error",
})


class ProducerError(Exception):
    """A failure with a fixed, publishable code. The code is the whole message."""

    def __init__(self, code: str):
        if code not in ERROR_CODES:
            code = "unexpected_error"
        super().__init__(code)
        self.code = code


# Fields that record when something happened. Never part of a semantic hash, at any depth.
TIME_KEYS = frozenset({"created_at", "observed_at", "decided_at", "imported_at", "checked_at"})
# A record's own id and hash, derived from the hash itself. Dropped at the top level only, so a plan still binds the
# snapshot hash it was prepared from.
SELF_KEYS = frozenset({"snapshot_sha256", "snapshot_id", "plan_sha256", "plan_id", "record_sha256",
                       "candidate_id", "decision_id"})


def _strip(obj: Any, exclude: frozenset[str]) -> Any:
    if isinstance(obj, dict):
        return {k: _strip(v, exclude) for k, v in obj.items() if k not in exclude}
    if isinstance(obj, list):
        return [_strip(v, exclude) for v in obj]
    return obj


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def canonical_hash(obj: Any) -> str:
    body = _strip(obj, TIME_KEYS)
    if isinstance(body, dict):
        body = {k: v for k, v in body.items() if k not in SELF_KEYS}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def record(kind: str, **fields: Any) -> dict:
    return {"kind": kind, "schema_version": SCHEMA_VERSION, **fields}


def check_record(rec: Any, kind: str, code: str) -> dict:
    if not isinstance(rec, dict) or rec.get("kind") != kind or rec.get("schema_version") != SCHEMA_VERSION:
        raise ProducerError(code)
    return rec


def write_json_atomic(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------- safe projections

# Keys that hold private operational detail. They live in the private store and never leave it through a projection.
PRIVATE_KEYS = frozenset({"private", "provider_handle", "signed_url", "source_path", "media_path", "raw_error"})


def project(obj: Any) -> Any:
    """The record as a caller may see it: private keys dropped, everything else unchanged."""
    if isinstance(obj, dict):
        return {k: project(v) for k, v in obj.items() if k not in PRIVATE_KEYS}
    if isinstance(obj, list):
        return [project(v) for v in obj]
    return obj
