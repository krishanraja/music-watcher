"""Key and mode, with Camelot output, tuned and scored on electronic music with known keys.

Method. Harmonic-percussive separation; a constant-Q spectrum of the harmonic part at three bins a semitone, centred
on the notes after estimating the track's tuning; log compression; folded to the twelve pitch classes; each moment
normalised so a loud passage cannot outvote the rest, then weighted by level so silence does not count. That pitch
profile is correlated with the 24 keys of a profile made from electronic dance music ("bgate", Faraldo, Jordà and
Herrera 2017, as published in Essentia), with a small lean toward minor.

Why. On the 604 electronic tracks of the GiantSteps Key dataset (expert key labels), the earlier method here
(chroma_cens against the Krumhansl-Kessler profiles) put the right key first on 43% of the half used for choosing.
The better pitch profile alone raised that to 58%; the lean to minor, set so the share of "major" answers matches
the share of major tracks (about one in seven), raised it to 63%. docs/KEY_BENCHMARK.md has the numbers on the half
never used for choosing, and how to run the benchmark again.

What it still gets wrong. About one answer in eight is a fifth away (a riff that leans on the 4th or 5th), and a major
track is found less often than a minor one. So a closely related key that scores nearly as well is named as "also
likely", and `--key` settles it in one word.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

PITCHES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
CAMELOT_MAJOR = ["8B", "3B", "10B", "5B", "12B", "7B", "2B", "9B", "4B", "11B", "6B", "1B"]
CAMELOT_MINOR = ["5A", "12A", "7A", "2A", "9A", "4A", "11A", "6A", "1A", "8A", "3A", "10A"]
# "bgate": median pitch profiles of electronic dance music with the four weakest degrees zeroed (Faraldo et al. 2017).
EDM_MAJOR = np.array([1.00, 0.00, 0.42, 0.00, 0.53, 0.37, 0.00, 0.77, 0.00, 0.38, 0.21, 0.30])
EDM_MINOR = np.array([1.00, 0.00, 0.36, 0.39, 0.00, 0.38, 0.00, 0.74, 0.27, 0.00, 0.42, 0.23])
MINOR_LEAN = 0.08  # added to every minor key's score; see the module docstring
ALT_MARGIN = 0.12  # a related key within this of the winner is named as "also likely"
HIGH_MARGIN, HIGH_SCORE, MEDIUM_MARGIN = 0.08, 0.6, 0.03
CQT_BINS_PER_OCTAVE, CQT_OCTAVES, CQT_HOP, LOG_GAIN = 36, 7, 4096, 10.0
MAJOR_SCALE = (0, 2, 4, 5, 7, 9, 11)
MINOR_SCALE = (0, 2, 3, 5, 7, 8, 10)


@dataclass
class KeyResult:
    tonic: str
    mode: str  # "major" | "minor"
    camelot: str
    score: float
    margin: float  # correlation gap to the runner-up key
    runner_up: str
    mode_tiebreak_used: bool
    alternative: str | None = None
    alternative_camelot: str | None = None
    alternative_reason: str = ""

    @property
    def name(self) -> str:
        return f"{self.tonic} {self.mode}"

    @property
    def confidence(self) -> str:
        if self.margin >= HIGH_MARGIN and self.score >= HIGH_SCORE:
            return "high"
        if self.margin >= MEDIUM_MARGIN:
            return "medium"
        return "low"


def _label(p: int, major: bool) -> str:
    return f"{PITCHES[p]} {'major' if major else 'minor'}"


def scale_notes(pitch: int, major: bool) -> set[int]:
    return {(pitch + i) % 12 for i in (MAJOR_SCALE if major else MINOR_SCALE)}


def camelot_of(pitch: int, major: bool) -> str:
    return (CAMELOT_MAJOR if major else CAMELOT_MINOR)[pitch]


# enharmonic spellings mapped onto PITCHES (which uses sharps)
FLATS = {"DB": "C#", "EB": "D#", "GB": "F#", "AB": "G#", "BB": "A#", "CB": "B", "FB": "E", "E#": "F", "B#": "C"}


def parse_key(text: str) -> tuple[int, bool]:
    """Parse "D minor", "Dm", "D min", "F# major", "Bb", "Bbm", "7A". Returns (pitch, is_major)."""
    t = text.strip()
    up = t.upper().replace(" ", "")
    if up[:-1].isdigit() and up[-1] in "AB":
        n = int(up[:-1])
        if 1 <= n <= 12:
            code = f"{n}{up[-1]}"
            if up[-1] == "B":
                return CAMELOT_MAJOR.index(code), True
            return CAMELOT_MINOR.index(code), False
    import re

    m = re.fullmatch(r"([A-Ga-g])([#b]?)\s*(major|maj|minor|min|m|M)?", t)
    if not m:
        raise ValueError(
            f"Could not read the key '{text}'. Use forms like 'D minor', 'Dm', 'F# major', 'Bb' or a Camelot code like '7A'."
        )
    letter, acc = m.group(1).upper(), m.group(2)
    if acc == "b":
        note = FLATS[f"{letter}B"] if f"{letter}B" in FLATS else letter
    elif acc == "#":
        note = FLATS.get(f"{letter}#", f"{letter}#")
    else:
        note = letter
    q = m.group(3)
    major = not (q in ("minor", "min", "m"))
    return PITCHES.index(note), major


def compatible_camelot(code: str) -> list[str]:
    """Same code, +/-1 on the wheel, and the relative major/minor."""
    n, lane = int(code[:-1]), code[-1]
    up = (n % 12) + 1
    down = ((n - 2) % 12) + 1
    other = "A" if lane == "B" else "B"
    return [code, f"{up}{lane}", f"{down}{lane}", f"{n}{other}"]


def related(a: tuple[int, bool], b: tuple[int, bool]) -> str | None:
    """How two different keys are related, in a producer's words, or None."""
    (ap, amaj), (bp, bmaj) = a, b
    if amaj == bmaj and (ap - bp) % 12 in (5, 7):
        return "a fifth apart"
    if amaj != bmaj and ap == bp:
        return "the same tonic, major against minor"
    if amaj != bmaj and ((amaj and (ap + 9) % 12 == bp) or (bmaj and (bp + 9) % 12 == ap)):
        return "relative major and minor"
    return None


def key_scores(chroma: np.ndarray) -> dict[tuple[int, bool], float]:
    scores: dict[tuple[int, bool], float] = {}
    for s in range(12):
        rot = np.roll(chroma, -s)
        scores[(s, True)] = float(np.corrcoef(rot, EDM_MAJOR)[0, 1])
        scores[(s, False)] = float(np.corrcoef(rot, EDM_MINOR)[0, 1]) + MINOR_LEAN
    return scores


def key_from_chroma(chroma: np.ndarray) -> KeyResult:
    if chroma.shape != (12,):
        raise ValueError(f"chroma must have shape (12,), got {chroma.shape}")
    scores = key_scores(chroma)
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (p, maj), chosen = ranked[0]
    (rp, rmaj), rscore = ranked[1]
    margin = max(chosen - rscore, 0.0)
    alt, alt_reason = None, ""
    # The best-scoring closely related key, if it is close behind; failing that, a near tie with anything. The gap is
    # the larger of the two ways of counting it, with and without the lean to minor, so the lean decides which key
    # goes first but never makes a clear major look like a tie with its minor.
    def raw(k: tuple[int, bool]) -> float:
        return scores[k] - (0.0 if k[1] else MINOR_LEAN)

    for k, v in ranked[1:]:
        how = related((p, maj), k)
        gap = max(chosen - v, raw((p, maj)) - raw(k))
        if how and gap < ALT_MARGIN:
            alt, alt_reason = k, f"the two keys are {how} and score within {gap:.2f} of each other"
            break
    if alt is None and margin < ALT_MARGIN / 2:
        alt, alt_reason = (rp, rmaj), f"the two keys score within {margin:.2f} of each other"
    return KeyResult(
        tonic=PITCHES[p],
        mode="major" if maj else "minor",
        camelot=(CAMELOT_MAJOR if maj else CAMELOT_MINOR)[p],
        score=round(chosen - (0.0 if maj else MINOR_LEAN), 3),
        margin=round(margin, 3),
        runner_up=_label(rp, rmaj),
        mode_tiebreak_used=False,
        alternative=_label(*alt) if alt else None,
        alternative_camelot=camelot_of(*alt) if alt else None,
        alternative_reason=alt_reason,
    )


def pitch_profile(y: np.ndarray, sr: int) -> np.ndarray:
    """The twelve-number pitch profile key_from_chroma reads (see the module docstring)."""
    import librosa

    yh = librosa.effects.harmonic(y)
    bpo = CQT_BINS_PER_OCTAVE
    tuning = float(librosa.estimate_tuning(y=yh, sr=sr))
    fmin = librosa.note_to_hz("C1") * 2 ** (-1 / bpo)  # so each note's three bins are a third below, on, a third above
    c = np.abs(librosa.cqt(yh, sr=sr, fmin=fmin, n_bins=CQT_OCTAVES * bpo, bins_per_octave=bpo, tuning=tuning,
                           hop_length=CQT_HOP))
    x = np.log1p(LOG_GAIN * c).reshape(CQT_OCTAVES, 12, 3, -1)
    frames = (x[:, :, 1] + 0.5 * (x[:, :, 0] + x[:, :, 2])).sum(axis=0)  # 12 x frames
    frames = frames / (frames.sum(axis=0, keepdims=True) + 1e-9)
    rms = librosa.feature.rms(y=yh, frame_length=CQT_HOP * 2, hop_length=CQT_HOP)[0]
    n = min(len(rms), frames.shape[1])
    w = rms[:n] / (rms[:n].sum() + 1e-9)
    return (frames[:, :n] * w[None, :]).sum(axis=1)


def analyze_key(y: np.ndarray, sr: int) -> KeyResult:
    return key_from_chroma(pitch_profile(y, sr))
