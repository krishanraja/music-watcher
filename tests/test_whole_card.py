"""One made-up bounce with known answers, measured by the whole of trackcard on every pull request.

The other tests check each part alone, and the check against a producer's ear needs audio that is never committed. Here
the bounce is built in memory, so its tempo, key and drops are known exactly. Only Demucs is left out: the stems are the
bounce's own parts, cut into envelopes the way `stems.separate` cuts them.
"""

from dataclasses import replace

import numpy as np
import pytest
import soundfile as sf

from ear import key_verdict, misses
from synth import SR, bass_line, hat, kick, place, progression
from trackcard import pipeline
from trackcard.stems import StemResult, compute_envelopes, drum_bands

BPM = 125.0
BAR = 240.0 / BPM
BARS = 64
# The low end plays in two blocks. The first drop is the louder one with a voice on top; the second is the main drop,
# because it is the last with a run-up before the outro. A rule that went by loudness or layers would pick the first.
FIRST = range(8, 24)  # bars 9 to 24
MAIN = range(40, 56)  # bars 41 to 56
TRUTH = {"bpm": 125, "key": "A minor",
         "events": {"0:15.36": "drop", "1:16.8": "main drop", "0:46.08": "cut"}}


def _parts() -> dict[str, np.ndarray]:
    n = int(BARS * BAR * SR)
    beat = BAR / 4
    pad = progression([("A", True), ("D", True), ("E", True), ("A", True)], chord_dur=BAR, repeats=BARS // 4)
    pad = np.pad(pad, (0, max(0, n - len(pad))))[:n] * 0.5
    drums, bass, voice = np.zeros(n), np.zeros(n), np.zeros(n)
    k, h = kick(), hat()
    tick = h * 0.3
    for i in range(BARS * 4):
        bar = i // 4
        level = 1.0 if bar in FIRST else 0.8 if bar in MAIN else 0.0
        if level:
            place(drums, k, i * beat, gain=level)
            place(drums, h, (i + 0.5) * beat, gain=0.5 * level)
        else:
            place(drums, tick, i * beat)  # a light tick keeps the tempo audible in the breakdown
    for block, level in ((FIRST, 0.5), (MAIN, 0.4)):
        a = int(block.start * BAR * SR)
        line = bass_line("A", BPM, len(block) * BAR)[: n - a] * level
        bass[a : a + len(line)] = line
    a = int(FIRST.start * BAR * SR)
    lead = progression([("A", True)], chord_dur=BAR, repeats=8)[: n - a] * 0.3
    voice[a : a + len(lead)] = lead
    top = np.max(np.abs(pad + drums + bass + voice)) / 0.8
    return {"drums": drums / top, "bass": bass / top, "vocals": voice / top, "other": pad / top}


@pytest.fixture(scope="module")
def card(tmp_path_factory):
    parts = _parts()
    wav = tmp_path_factory.mktemp("bounce") / "made-up.wav"
    sf.write(wav, sum(parts.values()), SR)
    stems = {name: x[None, :].astype(np.float32) for name, x in parts.items()}
    stems.update(drum_bands(stems["drums"], SR))
    known = StemResult(available=True, envelopes=compute_envelopes(stems, SR), device="the bounce's own parts")
    with pytest.MonkeyPatch.context() as m:
        m.setattr(pipeline, "separate", lambda native, sr: known)
        return pipeline.analyze(wav, sections_mode="laplacian")


def test_the_whole_card_gets_a_known_bounce_right(card):
    assert misses(card, TRUTH) == []
    assert key_verdict(card, TRUTH["key"]) == "main"  # the second suggestion does not count here
    assert [(d["bar"], d["main"]) for d in card.drops] == [(9, False), (41, True)]


def test_the_marking_refuses_a_wrong_card(card):
    bars_late = [{**d, "time": d["time"] + 2 * BAR} for d in card.drops]
    first_is_main = [{**d, "main": not d["main"]} for d in card.drops]
    assert any("BPM" in m for m in misses(replace(card, bpm=125.5), TRUTH))
    assert any("key" in m for m in misses(replace(card, key="G major", key_alternative=None), TRUTH))
    assert any("main drop" in m for m in misses(replace(card, drops=bars_late), TRUTH))
    assert any("main drop" in m for m in misses(replace(card, drops=first_is_main), TRUTH))
    swapped = replace(card, key="D minor", key_alternative="A minor")
    assert misses(swapped, TRUTH) == [] and key_verdict(swapped, TRUTH["key"]) == "alternative"
