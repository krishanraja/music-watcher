"""Structured intent plus a context snapshot -> one bounded, validated production plan.

Deterministic: the host (a conversation) turns Krish's words into a structured intent; this module never calls a model.
It routes by intent kind to operations the capability catalogue allows, fills arguments only from the intent and the
measured context, and leaves anything it cannot resolve as `unresolved` rather than guessing. One objective, at most
two treatments, one attempt per call. A plan is preparation: nothing here dispatches anything.
"""
from __future__ import annotations

import datetime as dt
import json
import re

from . import capabilities as caps
from .contracts import (ACTORS, INTENT_KINDS, PRESERVATION, ProducerError, canonical_hash, record, sha256_bytes)

MAX_TREATMENTS = 2
INPAINT_MAX_S = 60.0
HEX64 = re.compile(r"^[0-9a-f]{64}$")
CAND = re.compile(r"^cand-[0-9a-f]{16}$")

INTENT_KEYS = {"kind", "schema_version", "actor", "project", "intent_kind", "words", "changes", "preserve",
               "preservation_class", "purpose", "success_criteria", "collaborators", "provider", "treatments",
               "source_asset_sha256", "target_candidate_ids", "range", "instrumental", "gap_index", "query", "brief"}
# Words that look like authority. A model can write them; none of them grants anything.
APPROVAL_KEYS = {"approved", "approval", "approval_grant", "approval_grant_id", "grant", "authorized", "authorised",
                 "confirm", "confirmed", "budget_approved"}
TREATMENT_KEYS = {"label", "style", "description", "audio_influence", "negative_style", "lyrics", "title", "duration",
                  "weirdness", "style_influence", "variety", "loop", "tempo", "key"}
# The live limits of each field (Suno audio-create, audio-covers-create and sounds-create, read 2026-12-07).
TEXT_LIMITS = {"style": 1000, "negative_style": 1000, "lyrics": 5000, "title": 256, "description": 3000}
SOUND_DESCRIPTION_MAX = 500
UNIT = {"audio_influence", "weirdness", "style_influence"}  # 0 to 1
SUNO_KEYS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B", "Cm", "C#m", "Dm", "D#m", "Em", "Fm",
             "F#m", "Gm", "G#m", "Am", "A#m", "Bm")
# Which treatment fields each kind may carry. Anything else is refused, never silently dropped.
KIND_FIELDS = {
    "create_song": {"label", "style", "description", "negative_style", "lyrics", "title", "duration", "weirdness",
                    "style_influence", "variety"},
    "create_sound": {"label", "description", "title", "loop", "tempo", "key"},
}
BRIEF_KEYS = {"kind", "what", "purpose", "outcome", "style", "inspiration", "words", "rules_on", "surprise_me"}


def _number(v, lo, hi, whole=False):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or (whole and int(v) != v) or not lo <= v <= hi:
        raise ProducerError("value_out_of_range")
    return int(v) if whole else v


def _treatment(t: dict, i: int) -> dict:
    out = {"label": str(t.get("label") or "AB"[i])}
    for k, lim in TEXT_LIMITS.items():
        v = t.get(k)
        if v is not None and (not isinstance(v, str) or len(v) > lim):
            raise ProducerError("value_out_of_range")
        out[k] = v or None
    for k in UNIT:
        out[k] = _number(t.get(k), 0, 1)
    out["variety"] = _number(t.get("variety"), 0, 4, whole=True)
    out["duration"] = _number(t.get("duration"), 15, 360, whole=True)
    out["tempo"] = _number(t.get("tempo"), 1, 300, whole=True)
    if t.get("key") is not None and t.get("key") not in SUNO_KEYS:
        raise ProducerError("value_out_of_range")
    out["key"] = t.get("key")
    if t.get("loop") is not None and not isinstance(t.get("loop"), bool):
        raise ProducerError("value_out_of_range")
    out["loop"] = t.get("loop")
    out["given"] = sorted(k for k in t if t.get(k) is not None)
    return out


def _brief(raw: object) -> dict | None:
    """The studio brief's six slots in his words. Text only: no links, ids or contact details."""
    if raw is None:
        return None
    from ..engine import privacy

    if not isinstance(raw, dict) or set(raw) - BRIEF_KEYS:
        raise ProducerError("intent_invalid")
    flat = json.dumps(raw, ensure_ascii=False)
    if "://" in flat or privacy.scan(flat):
        raise ProducerError("private_value_in_record")
    rules = raw.get("rules_on") or []
    if not isinstance(rules, list) or not all(isinstance(r, str) for r in rules):
        raise ProducerError("intent_invalid")
    return {k: raw.get(k) for k in sorted(BRIEF_KEYS) if raw.get(k) not in (None, "", [])}


def normalise_intent(raw: object) -> tuple[dict, list[str]]:
    """(intent, blockers). Approval-like fields are dropped and recorded as a blocker, never honoured."""
    if not isinstance(raw, dict):
        raise ProducerError("intent_invalid")
    blockers = []
    approvalish = {k for k in raw if k.lower() in APPROVAL_KEYS}
    if approvalish:
        blockers.append("model_authored_approval")
    raw = {k: v for k, v in raw.items() if k not in approvalish}
    if set(raw) - INTENT_KEYS:
        raise ProducerError("intent_invalid")
    if raw.get("kind", "CreativeIntent") != "CreativeIntent" or raw.get("schema_version", 1) != 1:
        raise ProducerError("intent_invalid")
    if raw.get("actor") not in ACTORS:
        raise ProducerError("actor_unknown")
    if raw.get("intent_kind") not in INTENT_KINDS:
        raise ProducerError("intent_kind_unknown")
    pc = raw.get("preservation_class", "original_file_retained")
    if pc not in PRESERVATION:
        raise ProducerError("intent_invalid")
    treatments = raw.get("treatments") or [{}]
    if not isinstance(treatments, list):
        raise ProducerError("intent_invalid")
    if len(treatments) > MAX_TREATMENTS:
        raise ProducerError("too_many_treatments")
    norm_t = []
    for i, t in enumerate(treatments):
        if not isinstance(t, dict) or set(t) - TREATMENT_KEYS:
            raise ProducerError("intent_invalid")
        norm_t.append(_treatment(t, i))
    lists = {k: [str(x) for x in (raw.get(k) or [])] for k in ("changes", "preserve", "success_criteria",
                                                                "collaborators")}
    sha = raw.get("source_asset_sha256")
    if sha is not None and not (isinstance(sha, str) and HEX64.match(sha)):
        raise ProducerError("intent_invalid")
    targets = raw.get("target_candidate_ids") or []
    if not isinstance(targets, list) or any(not (isinstance(c, str) and CAND.match(c)) for c in targets):
        raise ProducerError("intent_invalid")
    if len(targets) > MAX_TREATMENTS:
        raise ProducerError("too_many_candidates")
    intent = record("CreativeIntent", actor=raw["actor"], project=raw.get("project"), intent_kind=raw["intent_kind"],
                    words=str(raw.get("words") or ""), **lists, preservation_class=pc,
                    purpose=str(raw.get("purpose") or "private_audition"), provider=raw.get("provider"),
                    treatments=norm_t, source_asset_sha256=sha, target_candidate_ids=targets,
                    range=raw.get("range"), instrumental=bool(raw.get("instrumental", False)),
                    gap_index=raw.get("gap_index"), query=raw.get("query"), brief=_brief(raw.get("brief")))
    return intent, blockers


# ---------------------------------------------------------------- operations

def _op(n: int, provider: str, tool: str, purpose: str, args: dict, *, unresolved=(), preservation=None,
        precision=None, notes=()) -> dict:
    spec = caps.op(provider, tool) or {}
    blockers = []
    refused = caps.refusal(provider, tool, args)
    if refused:
        blockers.append(refused)
    if caps.CATALOGUE.get(provider, {}).get("trial") == "deferred_edit_lane":
        blockers.append("provider_trial_deferred")
    side = spec.get("side_effect", "spend")
    if side != "read_free" and (spec.get("cost") or {}).get("kind") == "unknown":
        blockers.append("cost_unknown")
    if not caps.EVIDENCE.get(provider, {}).get("schema_verified"):
        blockers.append("schema_unverified")
    if unresolved:
        blockers.append("unresolved_argument")
    return {"op_id": f"op-{n}", "provider": provider, "tool": tool, "purpose": purpose, "side_effect": side,
            "cost": spec.get("cost"), "args": args, "unresolved": list(unresolved),
            "idempotency_key": None if not spec.get("idempotency_key") else "", "max_attempts": 1,
            "expected_outputs": (spec.get("cost") or {}).get("per_call_outputs"),
            "preservation_class": preservation, "precision": precision, "notes": list(notes),
            "capability": {"recorded_sha256": caps.recorded_sha256(provider, tool),
                           "evidence": caps.EVIDENCE.get(provider)},
            "blockers": blockers}


def _ref(what: str) -> dict:
    return {"$ref": what}


def _range_seconds(intent: dict, snap: dict) -> tuple[float, float, dict]:
    r = intent.get("range")
    if not isinstance(r, dict):
        raise ProducerError("range_invalid")
    musical = snap.get("musical") or {}
    if "start_s" in r or "end_s" in r:
        try:
            a, b = float(r["start_s"]), float(r["end_s"])
        except (KeyError, TypeError, ValueError):
            raise ProducerError("range_invalid") from None
        basis = {"basis": "seconds"}
    elif "start_bar" in r or "end_bar" in r:
        bpm, bar1 = (musical.get("tempo") or {}).get("bpm"), musical.get("bar1_s")
        if not bpm or bar1 is None:
            raise ProducerError("grid_unavailable")
        try:
            sb, eb = int(r["start_bar"]), int(r["end_bar"])  # one-based start, exclusive end
        except (KeyError, TypeError, ValueError):
            raise ProducerError("range_invalid") from None
        if sb < 1:
            raise ProducerError("range_invalid")
        bar_s = musical.get("beats_per_bar_assumed", 4) * 60.0 / float(bpm)
        a, b = bar1 + (sb - 1) * bar_s, bar1 + (eb - 1) * bar_s
        basis = {"basis": "bars", "start_bar": sb, "end_bar_exclusive": eb, "bpm": bpm, "bar1_s": bar1,
                 "beats_per_bar_assumed": musical.get("beats_per_bar_assumed", 4),
                 "tempo_confidence": (musical.get("tempo") or {}).get("confidence")}
    else:
        raise ProducerError("range_invalid")
    dur = musical.get("duration_s")
    if a < 0 or b <= a or (dur is not None and b > float(dur) + 0.5):
        raise ProducerError("range_invalid")
    return round(a, 3), round(b, 3), basis


def _route(intent: dict, snap: dict) -> tuple[list[dict], list[dict], str]:
    kind, t = intent["intent_kind"], intent["treatments"]
    pc = intent["preservation_class"]
    ops: list[dict] = []
    alts: list[dict] = []
    exact = pc == "exact_source_audio_retained"
    gen_notes = ["a generator reinterprets; it never promises the source audio is kept exactly"]

    if kind == "develop_idea_audio":
        if not intent["source_asset_sha256"]:
            raise ProducerError("intent_invalid")
        ops.append(_op(1, "suno", "audio-upload-create", "upload the owned original idea", {},
                       notes=["uploads spend no credits; the upload itself needs approval"]))
        ops.append(_op(2, "suno", "audio-upload-complete", "finish the upload", {"id": _ref("op-1.result.id")}))
        for i, tr in enumerate(t):
            args = {"id": _ref("op-2.result.id"), "style": tr["style"]}
            if tr["audio_influence"] is not None:
                args["controls"] = {"audio_influence": tr["audio_influence"]}
            o = _op(3 + i, "suno", "audio-covers-create", f"treatment {tr['label']}: a new direction on the idea",
                    args, unresolved=[] if tr["style"] else ["style"], preservation="reinterpretation_allowed",
                    notes=gen_notes)
            if exact:
                o["blockers"].append("preservation_unsupported")
            ops.append(o)
        return ops, alts, "validated_playable_candidates"

    if kind == "develop_idea_midi":
        if not intent["source_asset_sha256"]:
            raise ProducerError("intent_invalid")
        ops.append(_op(1, "suno", "midi-upload-create", "upload the owned MIDI sketch", {}))
        ops.append(_op(2, "suno", "midi-upload-complete", "finish the MIDI upload", {}))
        for i, tr in enumerate(t):
            o = _op(3 + i, "suno", "audio-create", f"treatment {tr['label']}: a song that plays the sketch",
                    {"midi_upload_id": _ref("op-2.result.midi_upload_id"), "description": tr["description"],
                     "model": "v6-wild"},
                    unresolved=[] if tr["description"] else ["description"], preservation="reinterpretation_allowed",
                    notes=gen_notes + ["v6-wild is the only model the provider accepts with a MIDI score"])
            if exact:
                o["blockers"].append("preservation_unsupported")
            ops.append(o)
        return ops, alts, "validated_playable_candidates"

    if kind == "edit_section":
        if len(intent["target_candidate_ids"]) != 1:
            raise ProducerError("intent_invalid")
        a, b, basis = _range_seconds(intent, snap)
        cand = intent["target_candidate_ids"][0]
        tr = t[0]
        o = _op(1, "suno", "audio-create", f"rewrite {a}-{b} s of the chosen candidate, described in words",
                {"reference_audio_ids": [_ref(f"candidate:{cand}.provider_handle")], "description": tr["description"]},
                unresolved=[] if tr["description"] else ["description"], preservation="reinterpretation_allowed",
                precision="natural_language_only",
                notes=["Suno edits by description; it has no time-range parameter, so the range is a request, "
                       "not a guarantee", f"range {a}-{b} s from {basis['basis']}"])
        o["range"] = {"start_s": a, "end_s": b, **basis}
        if exact:
            o["blockers"].append("preservation_unsupported")
        ops.append(o)
        alt = _op(1, "soundverse", "v5_inpaint", "the precise route: regenerate exactly this range",
                  {"song": _ref(f"candidate:{cand}.provider_handle"), "start_seconds": a, "end_seconds": b,
                   "instrumental": intent["instrumental"], "prompt": tr["style"]},
                  unresolved=[] if tr["style"] else ["prompt"], precision="explicit_range",
                  preservation="reinterpretation_allowed")
        alt["op_id"] = "alt-1"
        if b - a > INPAINT_MAX_S:
            alt["blockers"].append("range_too_long_for_inpaint")
        alts.append(alt)
        return ops, alts, "validated_playable_candidates"

    if kind == "find_layer":
        if intent.get("gap_index") is not None:
            gi = intent["gap_index"]
            gaps = snap.get("gaps") or []
            if not isinstance(gi, int) or isinstance(gi, bool) or not 0 <= gi < len(gaps):
                raise ProducerError("gap_unavailable")
            sp = gaps[gi].get("splice") or {}
            if sp.get("tool") != "describe_a_sound" or not isinstance(sp.get("args"), dict):
                raise ProducerError("gap_unavailable")
            notes = ["arguments come from the brief's measured gap"]
            if sp.get("key_confirm_needed"):
                notes.append("key_confirm_needed: the key had a close alternative, so it was left out of the query")
            ops.append(_op(1, "splice", "describe_a_sound", f"find a {gaps[gi].get('layer')} for bars "
                           f"{gaps[gi].get('bars')}", dict(sp["args"]), notes=notes))
        elif intent.get("query"):
            ops.append(_op(1, "splice", "describe_a_sound", "find a sound", {"query": str(intent["query"])}))
        else:
            raise ProducerError("intent_invalid")
        return ops, alts, "search_results_to_audition"

    if kind in KIND_FIELDS:
        for tr in t:
            extra = set(tr["given"]) - KIND_FIELDS[kind]
            if extra:
                raise ProducerError("request_conflict")
    if kind == "create_song":
        for i, tr in enumerate(t):
            ops.append(_song_op(1 + i, tr, intent["instrumental"], intent["target_candidate_ids"]))
        return ops, alts, "validated_playable_candidates"

    if kind == "create_sound":
        for i, tr in enumerate(t):
            ops.append(_sound_op(1 + i, tr, snap))
        return ops, alts, "validated_playable_candidates"

    if kind == "evaluate":
        cands = intent["target_candidate_ids"]
        if not cands:
            raise ProducerError("intent_invalid")
        for i, c in enumerate(cands):
            ops.append(_op(1 + i, "suno", "audio-analysis", "measure the candidate (free)",
                           {"id": _ref(f"candidate:{c}.provider_handle")},
                           notes=["works only for a clip in the Suno library"]))
        return ops, alts, "measured_comparison"

    raise ProducerError("intent_kind_unknown")


def _song_op(n: int, tr: dict, instrumental: bool, grown_from: list[str] | None = None) -> dict:
    """Suno audio-create. Custom mode (style, lyrics or instrumental) or simple mode (description alone); mixing them
    is refused here, as Suno would refuse it with a 400.

    `grown_from` names candidates already in the person's Suno library (takes they kept). The song is then made from
    them: simple mode only, so a description and no style, lyrics or the sliders that act on style tags."""
    if grown_from:
        return _grown_song_op(n, tr, instrumental, grown_from)
    if tr["description"] and (tr["style"] or tr["negative_style"] or (tr["lyrics"] and not instrumental)):
        raise ProducerError("request_conflict")
    if tr["negative_style"] and not tr["style"]:
        raise ProducerError("request_conflict")
    if tr["lyrics"] and instrumental:
        raise ProducerError("request_conflict")
    args: dict = {"instrumental": instrumental}
    for k in ("style", "negative_style", "lyrics", "title", "description", "duration"):
        if tr[k] is not None:
            args[k] = tr[k]
    controls = {k: tr[k] for k in ("style_influence", "weirdness", "variety") if tr[k] is not None}
    if controls:
        args["controls"] = controls
    notes = ["2 songs per call; per-song credit cost unknown until trial T2"]
    if controls or tr["negative_style"]:
        notes.append("controls and negative_style need the plan's advanced-controls grant")
    unresolved = []
    if not (tr["style"] or tr["description"] or tr["lyrics"]):
        unresolved.append("style")
    elif tr["style"] and not instrumental and not tr["lyrics"]:
        unresolved.append("lyrics")
        notes.append("a sung song in custom mode needs its lyrics; or set instrumental, or describe it in words")
    return _op(n, "suno", "audio-create", f"direction {tr['label']}: a new song sketch from the brief", args,
               unresolved=unresolved, notes=notes)


def _grown_song_op(n: int, tr: dict, instrumental: bool, grown_from: list[str]) -> dict:
    if tr["style"] or tr["negative_style"] or tr["lyrics"] or tr["style_influence"] is not None or tr["variety"] is not None:
        raise ProducerError("request_conflict")
    args: dict = {"reference_audio_ids": [_ref(f"candidate:{c}.provider_handle") for c in grown_from],
                  "instrumental": instrumental}
    for k in ("description", "title", "duration"):
        if tr[k] is not None:
            args[k] = tr[k]
    if tr["weirdness"] is not None:
        args["controls"] = {"weirdness": tr["weirdness"]}
    notes = ["2 songs per call; per-song credit cost unknown until a receipt",
             "made from the referenced takes; Suno does not promise their audio is kept exactly",
             "the description may name a referenced song by its title only, never by an id or a link"]
    return _op(n, "suno", "audio-create", f"direction {tr['label']}: a song grown from takes already kept", args,
               unresolved=[] if tr["description"] else ["description"], preservation="reinterpretation_allowed",
               notes=notes)


def _sound_op(n: int, tr: dict, snap: dict) -> dict:
    """Suno sounds-create: two takes of a one-shot, loop or effect, fitted to the track's tempo and key when known."""
    from .menu import SUNO_KEY

    desc = tr["description"]
    if desc is not None and len(desc) > SOUND_DESCRIPTION_MAX:
        raise ProducerError("value_out_of_range")
    args: dict = {"description": desc} if desc else {}
    args["loop"] = bool(tr["loop"])
    notes = []
    musical = snap.get("musical") or {}
    tempo, key = tr["tempo"], tr["key"]
    if tempo is None and (musical.get("tempo") or {}).get("bpm") and args["loop"]:
        tempo = int(round(float(musical["tempo"]["bpm"])))
        notes.append("tempo from the brief")
    if key is None and (musical.get("key") or {}).get("camelot"):
        if (musical.get("key") or {}).get("alternative"):
            notes.append("key_confirm_needed: the brief's key had a close alternative, so no key was set")
        else:
            key = SUNO_KEY.get(musical["key"]["camelot"])
            if key:
                notes.append("key from the brief")
    if tempo is not None:
        args["tempo"] = tempo
    if key is not None:
        args["key"] = key
    if tr["title"]:
        args["title"] = tr["title"]
    return _op(n, "suno", "sounds-create", f"take set {tr['label']}: two takes of the sound from the brief", args,
               unresolved=[] if desc else ["description"], notes=notes + ["2 takes per call, 1 credit each"])


# ---------------------------------------------------------------- the plan

def prepare(raw_intent: object, snap: dict, *, now: dt.datetime | None = None) -> dict:
    intent, plan_blockers = normalise_intent(raw_intent)
    if intent["actor"] != snap.get("actor"):
        raise ProducerError("actor_not_authorized")
    if intent["project"] != snap.get("project"):
        raise ProducerError("project_invalid")
    if intent["source_asset_sha256"] and snap.get("source_audio_sha256") not in (None, intent["source_asset_sha256"]):
        raise ProducerError("intent_invalid")
    taste = snap["taste"]
    accepted_ids = {c["claim_id"] for c in taste["accepted"]}
    if intent.get("brief") and set(intent["brief"].get("rules_on") or []) - accepted_ids:
        raise ProducerError("rule_not_accepted")
    ops, alts, completion = _route(intent, snap)
    fixed: dict[str, int] = {}
    unknown = []
    for o in ops:
        c = o.get("cost") or {}
        if o["side_effect"] == "read_free":
            continue
        if c.get("kind") == "fixed" and "credits" in c:
            fixed[c["unit"]] = fixed.get(c["unit"], 0) + c["credits"]
        elif c.get("kind") == "unknown":
            unknown.append(o["op_id"])
    plan = record(
        "ProductionPlan",
        created_at=(now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds"),
        project=intent["project"], actor=intent["actor"],
        context={"snapshot_id": snap["snapshot_id"], "snapshot_sha256": snap["snapshot_sha256"],
                 "source_commit": snap["source"]["commit"], "source_dirty": snap["source"]["dirty"],
                 "brief_sha256": (snap.get("brief") or {}).get("sha256"),
                 "card_sha256": (snap.get("card") or {}).get("sha256"),
                 "source_audio_sha256": intent["source_asset_sha256"],
                 "accepted_sha256": taste["accepted_sha256"], "approved_md_sha256": taste["approved_md_sha256"],
                 "claims_jsonl_sha256": taste["claims_jsonl_sha256"], "missing": snap.get("missing", [])},
        intent=intent,
        # The active person's accepted rules, by id. A host may use them in prompts; this module never writes them
        # into provider arguments, so a rule cannot silently turn into a parameter.
        style_rules=[{"claim_id": c["claim_id"], "owner": c["owner"], "text": c["text"],
                      "claim_sha256": c["claim_sha256"]} for c in taste["accepted"]],
        operations=ops, alternatives=alts,
        budget={"fixed": fixed, "unknown_cost_ops": unknown, "cost_bound_verified": not unknown,
                "currency": None},
        upload_permission="required" if any(o["side_effect"] == "upload_private_audio" for o in ops)
        else "not_needed",
        approval_grant_id=None, completion=completion, blockers=sorted(set(plan_blockers)),
    )
    core = canonical_hash(plan)
    for o in ops:
        if o["idempotency_key"] is not None:
            o["idempotency_key"] = "mw-" + sha256_bytes(f"{core}:{o['op_id']}".encode())[:40]
            o["args"]["idempotency_key"] = o["idempotency_key"]
    plan["state"] = plan_state(plan)
    plan["plan_sha256"] = canonical_hash(plan)
    plan["plan_id"] = "plan-" + plan["plan_sha256"][:16]
    return plan


def plan_state(plan: dict) -> str:
    if plan.get("blockers") or any(o["blockers"] for o in plan["operations"]):
        return "prepared_blocked"
    if all(o["side_effect"] == "read_free" for o in plan["operations"]):
        return "prepared_read_only"
    return "prepared_ready_for_approval"
