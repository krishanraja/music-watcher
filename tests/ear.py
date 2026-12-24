"""Marks one card against known answers: what a producer heard, or how a made-up bounce was built.

Used by the ear check on real bounces (`test_e2e_fixture.py`) and by the made-up bounce that runs on every pull
request (`test_whole_card.py`), so the marking itself is tested where no audio is committed.
"""

from __future__ import annotations

from trackcard.key import PITCHES, parse_key

BPM_WITHIN = 0.1
BUILD_BARS = 4  # where a build "starts" is fuzzy by ear and by measurement; everything else matches within one bar


def secs(mmss: str) -> float:
    m, s = mmss.split(":")
    return int(m) * 60 + float(s)


def key_verdict(card, heard: str) -> str:
    """"main" when the card's own key is right, "alternative" when only its second suggestion is, else "wrong"."""
    p, major = parse_key(heard)
    want = f"{PITCHES[p]} {'major' if major else 'minor'}"
    if card.key == want:
        return "main"
    return "alternative" if card.key_alternative == want else "wrong"


def misses(card, truth: dict) -> list[str]:
    """Every way the card disagrees with `truth` (same form as taste/ear-checks.json). The key passes here as the main
    key or the alternative; read `key_verdict` to tell the two apart."""
    out = []
    if "bpm" in truth and abs(card.bpm - truth["bpm"]) > BPM_WITHIN:
        out.append(f"BPM {card.bpm} vs {truth['bpm']}")
    if "key" in truth and key_verdict(card, truth["key"]) == "wrong":
        out.append(f"key {card.key} / alt {card.key_alternative} vs {truth['key']}")
    bar = 240.0 / card.bpm
    for d in truth.get("drops", []):
        t = secs(d)
        hits = [s for s in card.sections if abs(s.start - t) <= bar]
        if not hits or hits[0].energy != "peak":
            out.append(f"no peak section starting within one bar of {d}")
    for when, what in truth.get("events", {}).items():
        t = secs(when)
        if what in ("main drop", "drop"):
            ok = any(abs(d["time"] - t) <= bar and (d["main"] or what == "drop") for d in card.drops)
        elif what == "cut":
            ok = any(d.get("cut") and abs(d["cut"]["time"] - t) <= bar for d in card.drops)
        elif what == "build":
            ok = any(d.get("build") and abs(d["build"]["time"] - t) <= BUILD_BARS * bar for d in card.drops)
        else:
            ok = any(m["layer"] == what and m["delta_db"] > 0 and abs(m["time"] - t) <= bar for m in card.moments)
        if not ok:
            out.append(f"no {what} within one bar of {when}")
    return out
