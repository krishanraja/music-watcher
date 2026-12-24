"""End-to-end tests on real bounces. Nothing here is committed: tests/fixtures/ is gitignored.

1. test_real_bounce_end_to_end runs the full pipeline (with Demucs) on the first WAV found.
2. test_matches_producer_truth checks trackcard against what the producer heard, from
   taste/ear-checks.json (committed) and an optional private tests/fixtures/truth.json,
   for example:

   {
     "closure.wav": {"bpm": 125, "key": "D minor"},
     "closure_latest.wav": {"bpm": 125, "key": "D minor", "events": {"3:04": "main drop", "3:20": "tops"}}
   }

   The marking is in ear.py. bpm must match within 0.1; key must be the main key or the stated
   alternative, and a run where only the alternative is right says so in its warnings; each
   drop time must start a section (within one bar) whose energy is "peak".
   "events" maps a time to what happens there: "main drop", "drop", "cut" (the low
   end goes out before a drop), "build" (a drop's run-up starts), or a layer name
   (kick, tops, bass, vocals, other) that must rise within one bar of that time.
   Everything matches within one bar, except "build", which matches within four:
   where a build "starts" is fuzzy by ear and by measurement.
"""

import json
import warnings
from pathlib import Path

import pytest

from ear import key_verdict, misses
from trackcard.card import to_markdown
from trackcard.pipeline import analyze

FIX = Path(__file__).parent / "fixtures"
FIXTURES = sorted(p for p in FIX.glob("*") if p.suffix.lower() in {".wav", ".wave"})
# Ear checks: the committed taste/ear-checks.json, overlaid by a private
# tests/fixtures/truth.json if present. Audio stays local; only the facts are committed.
EAR_CHECKS = Path(__file__).parent.parent / "taste" / "ear-checks.json"
TRUTH_FILE = FIX / "truth.json"
TRUTH = {}
for _f in (EAR_CHECKS, TRUTH_FILE):
    if _f.exists():
        TRUTH.update(json.loads(_f.read_text()))


@pytest.mark.slow
@pytest.mark.skipif(not FIXTURES, reason="no WAV in tests/fixtures/ (add your own bounce to run this)")
def test_real_bounce_end_to_end():
    card = analyze(FIXTURES[0])
    md = to_markdown(card)
    assert 60 <= card.bpm <= 200
    assert card.camelot[-1] in "AB"
    assert card.sections and card.sections[0].start == 0.0
    assert abs(card.sections[-1].end - card.duration) < 0.5
    assert all(s.start_bar <= s.end_bar for s in card.sections)
    for h in ["## 1. Basics", "## 2. Section map", "## 3. Stem activity", "## 4. Frequency balance",
              "## 5. Loudness", "## 6. Splice brief"]:
        assert h in md
    if card.section_method != "allin1":
        assert any("fell back" in n or "single section" in n for n in card.notes)


@pytest.mark.slow
@pytest.mark.skipif(not TRUTH, reason="no tests/fixtures/truth.json (add what you heard to run this)")
@pytest.mark.parametrize("name", sorted(TRUTH))
def test_matches_producer_truth(name):
    path = FIX / name
    if not path.exists():
        pytest.skip(f"{name} is listed in truth.json but not in tests/fixtures/")
    truth = TRUTH[name]
    card = analyze(path, stems="events" in truth)  # moments need stems; the rest does not
    if "key" in truth and key_verdict(card, truth["key"]) == "alternative":
        warnings.warn(f"{name}: only the alternative key is right (main {card.key}, heard {truth['key']})", stacklevel=1)
    found = misses(card, truth)
    assert not found, "; ".join(found)
