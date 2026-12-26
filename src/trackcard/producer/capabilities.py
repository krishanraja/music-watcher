"""What each provider can actually do, as read from its live MCP tool catalogue on 2026-12-07.

Evidence levels are kept apart (architecture section 3.3):
  documented       the provider documents it
  connected        the host exposed the provider's tools and a free read call answered (2026-12-07)
  schema_verified  the op's input schema was read from the live catalogue; `recorded_sha256` hashes the subset
                   recorded here, NOT the provider's raw schema
  behavior_tested  an observed output met the op's contract. False for every op: nothing has been generated yet.

An op not listed here is not allowed. Account values (plan, credits, balances) are never recorded in this file: the
repository is public. docs/producer/PROVIDERS.md is the readable version of this catalogue.
"""
from __future__ import annotations

from .contracts import canonical_hash

READ_ON = "2026-12-07"

# cost kinds: fixed (credits known per call), none_documented (provider says it spends nothing), unknown
_SUNO = {
    "account-usage": {"side_effect": "read_free", "cost": {"kind": "none_documented"}},
    "audio-costs": {"side_effect": "read_free", "cost": {"kind": "none_documented"},
                    "notes": "the live credit price of stems, MIDI and a sound; read 2026-12-25: a sound 1, two-stem "
                             "10, twelve-stem 50, MIDI 10, matching the fixed costs recorded here; it gives no "
                             "price for a song"},
    "audio-retrieve": {"side_effect": "read_free", "cost": {"kind": "none_documented"}, "required": ["id"]},
    "audio-wait": {"side_effect": "read_free", "cost": {"kind": "none_documented"}},
    "audio-analysis": {"side_effect": "read_free", "cost": {"kind": "none_documented"}, "required": ["id"],
                       "notes": "beats, bpm, meter, sections, key, mood terms; never charged"},
    "audio-listen": {"side_effect": "read_free", "cost": {"kind": "none_documented"}, "required": ["id", "question"],
                     "notes": "a text answer about the audio; never charged; 200 a day"},
    "library-list": {"side_effect": "read_free", "cost": {"kind": "none_documented"}},
    "audio-upload-create": {"side_effect": "upload_private_audio", "cost": {"kind": "none_documented"},
                            "feature": "audio.upload",
                            "notes": "uploads spend no credits; Suno's terms on uploaded inputs apply (architecture S10)"},
    "audio-upload-complete": {"side_effect": "account_write", "cost": {"kind": "none_documented"}, "required": ["id"]},
    "midi-upload-create": {"side_effect": "upload_private_audio", "cost": {"kind": "unknown"}},
    "midi-upload-complete": {"side_effect": "account_write", "cost": {"kind": "unknown"}},
    "audio-create": {"side_effect": "spend", "cost": {"kind": "unknown", "per_call_outputs": 2},
                     "idempotency_key": True, "required": ["idempotency_key"],
                     "notes": "2 songs per call; reference_audio_ids edits by description only (no time-range "
                              "parameter); midi_upload_id needs model v6-wild; one receipt, 2026-12-26: a call in "
                              "simple mode with two references made 2 songs of about 100 s on v6.1 for 10 credits. "
                              "One receipt is not a price list, so the cost stays unknown"},
    "audio-covers-create": {"side_effect": "spend", "cost": {"kind": "unknown", "per_call_outputs": 2},
                            "idempotency_key": True, "required": ["id", "idempotency_key"],
                            "feature": "controls.advanced (for controls.audio_influence)",
                            "notes": "controls.audio_influence 0-1: how close the cover stays to the source"},
    "audio-extensions-create": {"side_effect": "spend", "cost": {"kind": "unknown"}, "idempotency_key": True,
                                "required": ["id", "idempotency_key", "continue_at"]},
    "audio-full-song": {"side_effect": "account_write", "cost": {"kind": "none_documented"}, "idempotency_key": True,
                        "required": ["id", "idempotency_key"], "notes": "joining a chain is free"},
    "audio-stems-create": {"side_effect": "spend", "cost": {"kind": "fixed", "by_mode": {"two": 10, "twelve": 50},
                                                            "unit": "suno_credits"},
                           "idempotency_key": True, "required": ["id", "idempotency_key", "mode"],
                           "feature": "generate.stems"},
    "audio-midi": {"side_effect": "spend", "cost": {"kind": "fixed", "credits": 10, "unit": "suno_credits"},
                   "required": ["id"], "notes": "documented as needing a Studio (Premier) plan"},
    "sounds-create": {"side_effect": "spend", "cost": {"kind": "fixed", "credits": 2, "unit": "suno_credits",
                                                       "per_call_outputs": 2},
                      "idempotency_key": True, "required": ["idempotency_key", "description"],
                      "notes": "two sounds per call, 1 credit each"},
    "audio-download": {"side_effect": "spend", "cost": {"kind": "fixed", "credits": 1, "unit": "suno_download_credits",
                                                        "when": "the first answer says requires_credit"},
                       "required": ["id"], "notes": "call without confirm first; confirm only with approval"},
}

_SPLICE = {
    "describe_a_sound": {"side_effect": "read_free", "cost": {"kind": "none_documented"}, "required": ["query"]},
    "find_similar_sounds": {"side_effect": "read_free", "cost": {"kind": "none_documented"},
                            "required": ["asset_uuid"]},
    "find_compatible_sounds": {"side_effect": "read_free", "cost": {"kind": "none_documented"},
                               "required": ["seed_asset_uuids"], "notes": "results give the pitch shift to sit in key"},
    "download_asset": {"side_effect": "spend", "cost": {"kind": "fixed", "credits": 1, "unit": "splice_credits",
                                                        "when": "first download of an asset; repeats are free"},
                       "required": ["asset_uuid"]},
    "create_stack": {"side_effect": "account_write", "cost": {"kind": "unknown"}, "required": ["asset_uuid"],
                     "notes": "seed must be a loop; generate_public_url must stay false"},
    "prompt_to_stack": {"side_effect": "account_write", "cost": {"kind": "unknown"}, "required": ["prompt"]},
    "update_stack": {"side_effect": "account_write", "cost": {"kind": "unknown"}, "required": ["stack_uuid"]},
}

# Soundverse: highly additive for precise editing only (the lane the v1.0 architecture gave to Ableton). Listed so a
# plan can name the precise alternative; not dispatchable until its own approved trial.
_SOUNDVERSE = {
    "v1_check_token_balance": {"side_effect": "read_free", "cost": {"kind": "none_documented"}},
    "v5_inpaint": {"side_effect": "spend", "cost": {"kind": "unknown", "unit": "soundverse_tokens"},
                   "notes": "one region by start/end seconds (about a minute or less); instrumental=true needs a style "
                            "prompt, no lyrics; returns the full song with that region regenerated; Creator plan"},
    "v5_stem_generate": {"side_effect": "spend", "cost": {"kind": "unknown", "unit": "soundverse_tokens"},
                         "required": ["stem_type"], "notes": "one new part fitted to a source song, same length"},
    "v5_remove_section": {"side_effect": "spend", "cost": {"kind": "unknown"}, "required": ["start_time", "end_time"],
                          "notes": "beat-snapped cut, no crossfade, tempo and pitch unchanged"},
    "v5_repeat_bars": {"side_effect": "spend", "cost": {"kind": "unknown"},
                       "required": ["start_bar", "num_bars", "repeat_times"]},
    "studio_edit": {"side_effect": "account_write", "cost": {"kind": "none_documented"},
                    "required": ["project_id", "actions"],
                    "notes": "MIDI and arrangement timeline; every result carries an undo batch; free"},
}

CATALOGUE: dict[str, dict] = {
    "suno": {"endpoint": "https://api.suno.com/mcp", "trial": "first", "ops": _SUNO},
    "splice": {"endpoint": "https://mcp.splice.com/mcp", "trial": "first", "ops": _SPLICE},
    "soundverse": {"endpoint": "https://mcp.soundverse.ai/mcp", "trial": "deferred_edit_lane", "ops": _SOUNDVERSE},
}

EVIDENCE = {p: {"documented": True, "connected": True, "schema_verified": True, "behavior_tested": False,
                "read_on": READ_ON} for p in CATALOGUE}

# Named so a reader sees the refusal; anything unlisted is refused anyway.
DENIED = {
    "suno": {"account-upgrade", "audio-edit", "audio-like", "audio-unlike", "playlists-create", "playlists-add-clips",
             "playlists-remove-clips", "workspaces-create", "workspaces-update-clips", "voices-start",
             "characters-save", "image-create", "video-create", "video-assemble", "sequence-create",
             "sequence-generate", "speech-create"},
    "splice": {"share_stack"},
    "soundverse": {"pdl-cosmos-v1_distribution", "dna-train-v1_train_artist_dna", "rvc-train_train_voice",
                   "vocal-clone-v9_vocal_clone", "computer-use_browse", "v5_draft_outreach", "v5_playlist_pitch",
                   "file-manager_manage_file"},
}


def op(provider: str, tool: str) -> dict | None:
    p = CATALOGUE.get(provider)
    return None if p is None else p["ops"].get(tool)


def recorded_sha256(provider: str, tool: str) -> str | None:
    o = op(provider, tool)
    return None if o is None else canonical_hash({"provider": provider, "tool": tool, **o})


def refusal(provider: str, tool: str, args: dict | None = None) -> str | None:
    """Why this call may never be prepared, or None. A refusal is final; it is not a missing approval."""
    args = args or {}
    if tool in DENIED.get(provider, set()):
        return "op_denied"
    if op(provider, tool) is None:
        return "op_not_allowlisted"
    if args.get("generate_public_url") is True:
        return "public_link_denied"
    if tool == "audio-download" and args.get("confirm") is True:
        return "download_confirm_not_preparable"
    if args.get("max_mode") is True:
        return "max_mode_needs_explicit_request"
    return None
