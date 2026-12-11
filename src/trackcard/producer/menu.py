"""The studio brief's quick picks: one-tap options built only from this person's own files.

The studio-brief skill (.claude/skills/studio-brief/) asks one open question, then fills the gaps with taps. Every
option it offers comes from here, so a tap is usually a yes to something already true of the person's taste:

- families: the style families of THIS person's playlist graph, ranked by share, each with the tempo range measured
  across its tracks (taste/graph or taste/calvin/graph);
- feel: paired feel words, each tied to vocabulary signals (taste/brain/vocab.json) and to the Suno style tags it adds;
- rules: this person's accepted rules only (APPROVED.md, hash-verified), each with the tags it adds;
- project: the brief's tempo, key (and Suno's spelling of it) and gaps, when a project is named;
- find(): a playlist track looked up by artist or title, returned as measured traits, so an inspiration becomes
  numbers rather than a name sent to a generator.

The tag phrases are Claude's read of how each signal is said to a generator; the signals themselves are Krish's
vocabulary. Nothing here calls a provider.
"""
from __future__ import annotations

import csv
import json
import re
import statistics
from pathlib import Path

from ..key import CAMELOT_MAJOR, CAMELOT_MINOR, PITCHES
from . import context
from .contracts import ProducerError

# Suno's key list for sounds-create ("C".."B", "Cm".."Bm"), keyed by Camelot code.
SUNO_KEY = {**{c: PITCHES[p] for p, c in enumerate(CAMELOT_MAJOR)},
            **{c: PITCHES[p] + "m" for p, c in enumerate(CAMELOT_MINOR)}}

KINDS = [
    {"id": "song", "label": "A song sketch", "route": "suno audio-create", "intent_kind": "create_song",
     "cost": "unknown until T2"},
    {"id": "loop", "label": "A loop", "route": "suno sounds-create (loop)", "intent_kind": "create_sound",
     "cost": "2 Suno credits for 2 takes"},
    {"id": "one_shot", "label": "A one-shot", "route": "suno sounds-create", "intent_kind": "create_sound",
     "cost": "2 Suno credits for 2 takes"},
    {"id": "sound_effect", "label": "A sound effect", "route": "suno sounds-create", "intent_kind": "create_sound",
     "cost": "2 Suno credits for 2 takes"},
    {"id": "find_sample", "label": "Find a sample on Splice", "route": "splice describe_a_sound",
     "intent_kind": "find_layer", "cost": "free (search only)"},
]

PURPOSES = [
    {"id": "this_track", "label": "For a track I'm making", "uses": "the project's tempo, key and gaps"},
    {"id": "new_idea", "label": "A new idea", "uses": "nothing fixed: tempo and key come from the style"},
    {"id": "reference", "label": "A reference to steer me", "uses": "a short sketch, not for the track itself"},
]

# Every vocabulary signal, as said to a generator (my read). A test checks this covers vocab.json exactly.
SIGNAL_TAGS = {
    "groove.tempo_118_125": "120 BPM", "groove.tempo_under_110": "downtempo", "groove.tempo_126_plus": "128 BPM",
    "groove.percussive_groove": "percussive groove", "groove.melodic_percussion": "melodic percussion",
    "groove.call_and_response_rhythm": "call and response rhythm", "groove.textured_snare": "textured snare",
    "harmony.minor_key": "minor key", "harmony.major_key": "major key", "harmony.lush_chords": "lush chords",
    "harmony.piano": "piano", "harmony.synth_chords": "synth chords",
    "harmony.call_and_response_melody": "call and response melody",
    "sound_design.growl_bass": "growling bass", "sound_design.percussive_bass": "percussive bassline",
    "sound_design.organic_textures": "organic textures", "sound_design.signature_fx_hit": "signature fx hit",
    "sound_design.guitar": "guitar", "sound_design.brass": "brass",
    "arrangement.quick_to_groove": "groove from the first bar", "arrangement.long_intro": "long intro",
    "arrangement.held_energy": "sustained energy", "arrangement.multiple_breakdowns": "multiple breakdowns",
    "arrangement.club_length": "extended club mix", "arrangement.solo_tease": "solo tease",
    "arrangement.contrast_moments": "dynamic contrast", "arrangement.build_into_drop": "big build into the drop",
    "mix.warm_low_end": "warm deep sub", "mix.soft_top": "soft highs", "mix.airy_top": "airy highs",
    "mix.dynamic_master": "dynamic", "mix.dense_master": "dense powerful mix", "mix.stereo_movement": "wide stereo panning",
    "mix.crisp_drums": "crisp drums",
    "vocal.vocal_chops": "chopped vocal samples", "vocal.song_vocal": "sung vocal", "vocal.instrumental": "instrumental",
}

# Paired feel words: each pole names the vocabulary signals it stands for (my read of the pairing).
FEEL = [
    {"axis": "energy", "poles": [
        {"word": "rolling", "signals": ["groove.percussive_groove", "arrangement.held_energy"], "extra": ["hypnotic"]},
        {"word": "punchy", "signals": ["mix.crisp_drums", "mix.dense_master"], "extra": ["driving"]}]},
    {"axis": "time of night", "poles": [
        {"word": "late night", "signals": ["harmony.minor_key", "mix.warm_low_end"], "extra": ["dark"]},
        {"word": "sunrise", "signals": ["harmony.major_key", "harmony.lush_chords"], "extra": ["euphoric"]}]},
    {"axis": "space", "poles": [
        {"word": "warm and close", "signals": ["mix.warm_low_end", "mix.soft_top"], "extra": []},
        {"word": "wide and airy", "signals": ["mix.airy_top", "mix.stereo_movement"], "extra": []}]},
    {"axis": "journey", "poles": [
        {"word": "straight in", "signals": ["arrangement.quick_to_groove"], "extra": []},
        {"word": "slow build", "signals": ["arrangement.long_intro", "arrangement.build_into_drop"], "extra": []}]},
    {"axis": "voice", "poles": [
        {"word": "instrumental", "signals": ["vocal.instrumental"], "extra": []},
        {"word": "vocal chops", "signals": ["vocal.vocal_chops"], "extra": []},
        {"word": "a sung vocal", "signals": ["vocal.song_vocal"], "extra": []}]},
]

# Two directions for every brief: the same words, a different freedom. Suno controls (advanced-controls grant).
DIRECTIONS = [
    {"label": "Close", "means": "stays on your words", "controls": {"variety": 1, "weirdness": 0.25,
                                                                   "style_influence": 0.8}},
    {"label": "Brave", "means": "takes your words somewhere new", "controls": {"variety": 3, "weirdness": 0.6,
                                                                             "style_influence": 0.5}},
]


def tags_for(signals: list[str]) -> list[str]:
    return [SIGNAL_TAGS[s] for s in signals if s in SIGNAL_TAGS]


def _graph(repo: Path, actor: str) -> Path:
    return context.brain_dir(repo, actor) / "graph"


def _rows(repo: Path, actor: str) -> list[dict]:
    p = _graph(repo, actor) / "tracks.csv"
    if not p.exists():
        raise ProducerError("brain_unavailable")
    with p.open(newline="") as f:
        return list(csv.DictReader(f))


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def families(repo: Path, actor: str) -> list[dict]:
    rows = _rows(repo, actor)
    p = _graph(repo, actor) / "families.json"
    defs = json.loads(p.read_text()).get("families", {}) if p.exists() else {}
    out = []
    for fid, d in defs.items():
        mine = [r for r in rows if r.get("primary_family") == fid]
        bpms = sorted(b for b in (_num(r.get("bpm")) for r in mine) if b)
        if not mine:
            continue
        q = statistics.quantiles(bpms, n=4) if len(bpms) >= 4 else [bpms[0], None, bpms[-1]] if bpms else [None] * 3
        out.append({"id": fid, "name": d.get("name", fid), "description": d.get("description", ""),
                    "tracks": len(mine), "share": round(len(mine) / len(rows), 3),
                    "tempo_measured": None if q[0] is None else f"{round(q[0])}-{round(q[-1])} BPM",
                    "source": "family: Claude's read of the artists; tempo: measured by trackcard"})
    return sorted(out, key=lambda x: -x["tracks"])


def find(repo: Path, actor: str, text: str, limit: int = 5) -> list[dict]:
    """Playlist tracks whose artist or title contains every word of `text`, as measured traits."""
    words = [w for w in re.split(r"\W+", (text or "").lower()) if w]
    if not words:
        return []
    out = []
    for r in _rows(repo, actor):
        hay = f"{r.get('artists', '')} {r.get('title', '')}".lower()
        if all(w in hay for w in words):
            out.append({"artists": r.get("artists"), "title": r.get("title"), "bpm": _num(r.get("bpm")),
                        "key": r.get("key"), "camelot": r.get("camelot"),
                        "suno_key": SUNO_KEY.get(r.get("camelot") or ""), "family": r.get("primary_family"),
                        "energy_arc": r.get("energy_arc"), "drops": _num(r.get("drops")),
                        "intro_bars": _num(r.get("intro_bars_before_first_peak")),
                        "duration_s": _num(r.get("duration_s")), "full_track": r.get("full_track") == "True",
                        "source": "measured by trackcard" + ("" if r.get("full_track") == "True" else
                                                             " (preview only)")})
            if len(out) >= limit:
                break
    return out


def project_facts(repo: Path, project: str) -> dict:
    brief, _, _ = context.load_brief(repo, project)
    c = brief.get("context") or {}
    tempo, key = c.get("tempo") or {}, c.get("key") or {}
    gaps = [{"index": i, "layer": g.get("layer"), "bars": g.get("bars"), "gap": g.get("gap"), "tags": g.get("tags")}
            for i, g in enumerate(brief.get("gaps") or [])]
    p = brief.get("project") or {}
    return {"slug": project, "title": p.get("title") if isinstance(p, dict) else None,
            "bpm": tempo.get("bpm"), "key": key.get("name"), "camelot": key.get("camelot"),
            "suno_key": SUNO_KEY.get(key.get("camelot") or ""), "key_alternative": key.get("alternative"),
            "gaps": gaps}


def menu(repo: Path, actor: str, project: str | None = None) -> dict:
    taste = context.accepted_claims(repo, actor)
    rules = [{"claim_id": c["claim_id"], "text": c.get("text"), "tags": tags_for([c["claim_id"]])}
             for c in taste["accepted"]]
    fams = families(repo, actor)
    proj = project_facts(repo, project) if project else None
    starters = []
    if proj and proj["gaps"]:
        g = proj["gaps"][0]
        starters.append({"label": f"A {g['layer'] or 'missing'} loop for {proj['title'] or project}", "kind": "loop",
                         "purpose": "this_track", "from": f"the brief's first gap (bars {g['bars']})"})
    elif rules:
        starters.append({"label": f"A loop built on your {rules[0]['tags'][0] if rules[0]['tags'] else 'rule'}",
                         "kind": "loop", "purpose": "new_idea", "from": f"your accepted rule {rules[0]['claim_id']}"})
    if fams:
        starters.append({"label": f"A {fams[0]['name']} song sketch", "kind": "song", "purpose": "new_idea",
                         "from": f"your biggest playlist family ({fams[0]['tracks']} tracks)"})
    starters.append({"label": "Surprise me", "kind": None, "purpose": None,
                     "from": "Claude picks from your families and rules, and says which"})
    return {"actor": actor, "kinds": KINDS, "purposes": PURPOSES, "families": fams, "feel": FEEL,
            "rules": rules, "rules_note": "only this person's accepted rules; pending proposals are left out",
            "directions": DIRECTIONS, "project": proj, "starters": starters}
