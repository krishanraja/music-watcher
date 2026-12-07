"""Measure a candidate against its source, for the battle test (trials.py). Local only; no provider is called.

Two measures the provider schemas cannot answer:

- chroma_similarity: does the source idea's harmonic shape appear in the candidate? The source's chroma sequence is
  matched against the candidate by subsequence DTW (cosine), at each of the 12 transpositions; the best match wins and
  its shift is reported. 1.0 is the same harmonic sequence; unrelated material lands well below. A proxy for
  "recognisable", never a substitute for Krish's ear.
- outside_change_db / inside_change_db: after aligning the two files (cross-correlation within 1 s) and matching level
  with one gain fitted outside the region (a loudness change is not an edit), the difference's RMS relative to the
  source's, in dB, outside and inside the edited region. A precise edit is near silence outside (<= -30 dB) and a
  real change inside. 0.25 s either side of each boundary is left out of both.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .contracts import ProducerError, sha256_file

SR = 22050
HOP = 2048
MAX_LAG_S = 1.0
GUARD_S = 0.25
FLOOR_DB = -120.0


def _load(path: Path) -> np.ndarray:
    import librosa

    try:
        y, _ = librosa.load(str(path), sr=SR, mono=True)
    except Exception as exc:
        raise ProducerError("media_unreadable") from exc
    if y.size < SR:
        raise ProducerError("media_unreadable")
    return y


def _chroma(y: np.ndarray) -> np.ndarray:
    import librosa

    return librosa.feature.chroma_stft(y=y, sr=SR, hop_length=HOP)


def chroma_similarity(src: np.ndarray, cand: np.ndarray) -> tuple[float, int]:
    import librosa

    a, b = _chroma(src), _chroma(cand)
    if a.shape[1] > b.shape[1]:
        a, b = b, a
    best, shift = -1.0, 0
    for s in range(12):
        D, wp = librosa.sequence.dtw(X=np.roll(a, s, axis=0), Y=b, metric="cosine", subseq=True)
        cost = float(D[wp[0, 0], wp[0, 1]]) / max(len(wp), 1)  # librosa ends the path at the best column
        sim = 1.0 - cost
        if sim > best:
            best, shift = sim, s
    shift = shift if shift <= 6 else shift - 12
    return round(best, 3), shift


def align(src: np.ndarray, cand: np.ndarray) -> tuple[np.ndarray, float]:
    """Shift cand so it lines up with src; returns the shifted cand and the offset in seconds (cand later = +)."""
    from scipy.signal import correlate

    n = min(len(src), len(cand), 30 * SR)
    c = correlate(cand[:n], src[:n], mode="full", method="fft")
    lags = np.arange(-n + 1, n)
    keep = np.abs(lags) <= int(MAX_LAG_S * SR)
    lag = int(lags[keep][np.argmax(c[keep])])
    out = cand[lag:] if lag >= 0 else np.concatenate([np.zeros(-lag, dtype=cand.dtype), cand])
    return out, round(lag / SR, 4)


def _db(diff: np.ndarray, ref: np.ndarray) -> float:
    r = float(np.sqrt(np.mean(ref ** 2))) if ref.size else 0.0
    d = float(np.sqrt(np.mean(diff ** 2))) if diff.size else 0.0
    if r == 0.0:
        return 0.0 if d > 0 else FLOOR_DB
    return round(max(FLOOR_DB, 20 * np.log10(max(d, 1e-12) / r)), 1)


def region_change(src: np.ndarray, cand: np.ndarray, start_s: float, end_s: float) -> dict:
    if not 0 <= start_s < end_s:
        raise ProducerError("region_invalid")
    cand, offset = align(src, cand)
    n = min(len(src), len(cand))
    if end_s * SR > n:
        raise ProducerError("region_invalid")
    s, c = src[:n], cand[:n]
    t = np.arange(n) / SR
    inside = (t >= start_s + GUARD_S) & (t < end_s - GUARD_S)
    outside = (t < start_s - GUARD_S) | (t >= end_s + GUARD_S)
    if not inside.any() or not outside.any():
        raise ProducerError("region_invalid")
    denom = float(np.dot(c[outside], c[outside]))
    gain = float(np.dot(c[outside], s[outside]) / denom) if denom > 0 else 1.0
    c = c * gain
    return {"alignment_offset_s": offset, "gain_db": round(20 * np.log10(abs(gain)), 2) if gain else None,
            "outside_change_db": _db(c[outside] - s[outside], s[outside]),
            "inside_change_db": _db(c[inside] - s[inside], s[inside])}


def _relations(src_path: Path, cand_path: Path) -> dict:
    from ..engine.brief import _bpm_ok, _camelot_ok
    from ..pipeline import analyze

    from ..audio import TrackcardError

    try:
        a, b = analyze(src_path, stems=False).to_dict(), analyze(cand_path, stems=False).to_dict()
    except TrackcardError as exc:
        raise ProducerError("media_unreadable") from exc
    bpm_a, bpm_b = a.get("likely_project_bpm") or a.get("bpm"), b.get("likely_project_bpm") or b.get("bpm")
    cam_a, cam_b = a.get("camelot"), b.get("camelot")
    return {"bpm": [bpm_a, bpm_b], "bpm_agree": bool(bpm_a and bpm_b and _bpm_ok(bpm_a, bpm_b)),
            "key": [a.get("key"), b.get("key")], "camelot": [cam_a, cam_b],
            "key_relation": "same" if cam_a and cam_a == cam_b else
            "compatible" if cam_a and cam_b and _camelot_ok(cam_a, cam_b) else "other",
            "duration_s": [round(a.get("duration", 0), 1), round(b.get("duration", 0), 1)]}


def compare(source: Path, candidate: Path, region: tuple[float, float] | None = None, cards: bool = True) -> dict:
    """Every number the battle test reads from a source and a candidate. No path appears in the result."""
    for p in (source, candidate):
        if not Path(p).is_file():
            raise ProducerError("file_not_found")
    src, cand = _load(source), _load(candidate)
    sim, shift = chroma_similarity(src, cand)
    out = {"kind": "Comparison", "source_sha256": sha256_file(source), "candidate_sha256": sha256_file(candidate),
           "chroma_similarity": sim, "chroma_shift_semitones": shift, "region": None}
    if region is not None:
        out["region"] = {"start_s": region[0], "end_s": region[1], **region_change(src, cand, *region)}
    if cards:
        out["cards"] = _relations(Path(source), Path(candidate))
    return out
