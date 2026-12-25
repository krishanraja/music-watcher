#!/usr/bin/env python3
"""Score trackcard's key reading on electronic music with known keys (the GiantSteps Key dataset).

    python tools/key_benchmark.py fetch --cache ~/.cache/music-watcher/giantsteps   # once: labels and 604 previews, 850 MB
    python tools/key_benchmark.py run   --cache ~/.cache/music-watcher/giantsteps --split test

The dataset is 604 two-minute previews of electronic dance music with expert key labels (Knees et al., ISMIR 2015).
The audio never enters this repository: the cache must be outside it, and the command refuses a cache inside.

Two halves, split by a hash of each track's id. `dev` is for choosing between methods; `test` is read only to report
a method already chosen. A number from `test` stops meaning anything the moment a change is tuned against it, so tune
on `dev`.

Scores: `exact` is the right key first. `weighted` is the MIREX score, which gives part credit for a related key
(a fifth away 0.5, relative major or minor 0.3, same tonic in the other mode 0.2).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LABELS_ZIP = "https://codeload.github.com/GiantSteps/giantsteps-key-dataset/zip/refs/heads/master"
AUDIO_URL = "https://www.cp.jku.at/datasets/giantsteps/backup/{id}.LOFI.mp3"
WEIGHTS = {"exact": 1.0, "fifth": 0.5, "relative": 0.3, "parallel": 0.2, "other": 0.0}


def cache_dir(arg: str) -> Path:
    p = Path(os.path.expanduser(arg)).resolve()
    if p == REPO or REPO in p.parents:
        sys.exit("the cache must be outside the repository: audio is never committed")
    return p


def split_of(track_id: str) -> str:
    return "dev" if int(hashlib.sha1(track_id.encode()).hexdigest(), 16) % 2 == 0 else "test"


def relation(est: tuple[int, bool], ref: tuple[int, bool]) -> str:
    (ep, emaj), (rp, rmaj) = est, ref
    if est == ref:
        return "exact"
    if emaj == rmaj and (ep - rp) % 12 in (5, 7):
        return "fifth"
    if emaj != rmaj and ((rmaj and (rp + 9) % 12 == ep) or (not rmaj and (rp + 3) % 12 == ep)):
        return "relative"
    if emaj != rmaj and ep == rp:
        return "parallel"
    return "other"


def fetch(cache: Path) -> None:
    (cache / "audio").mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(LABELS_ZIP, timeout=120) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    labels = {n.split("/")[-1].replace(".LOFI.key", ""): z.read(n).decode().strip()
              for n in z.namelist() if n.endswith(".key")}
    (cache / "labels.json").write_text(json.dumps(labels, indent=1, sort_keys=True))

    def one(tid: str) -> bool:
        dest = cache / "audio" / f"{tid}.mp3"
        if dest.exists() and dest.stat().st_size > 100_000:
            return True
        try:
            with urllib.request.urlopen(AUDIO_URL.format(id=tid), timeout=120) as r:
                dest.write_bytes(r.read())
            return True
        except OSError:
            return False

    with ThreadPoolExecutor(8) as pool:
        ok = sum(pool.map(one, sorted(labels)))
    print(f"{len(labels)} labels; {ok} audio files in {cache / 'audio'}")


def _read(job: tuple[str, str]) -> tuple[str, dict]:
    for v in ("NUMBA_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ.setdefault(v, "1")
    import warnings

    warnings.filterwarnings("ignore")
    import librosa

    from trackcard.audio import ANALYSIS_SR
    from trackcard.key import analyze_key

    tid, path = job
    try:
        y, sr = librosa.load(path, sr=ANALYSIS_SR, mono=True)  # the same mono signal trackcard analyses
        k = analyze_key(y, sr)
    except Exception as e:  # one unreadable file must not lose the run
        return tid, {"error": type(e).__name__}
    return tid, {"key": k.name, "alternative": k.alternative, "confidence": k.confidence, "margin": k.margin}


def run(cache: Path, split: str, workers: int, out: Path | None) -> dict:
    sys.path.insert(0, str(REPO / "src"))
    from trackcard import __version__
    from trackcard.key import parse_key

    labels = json.loads((cache / "labels.json").read_text())
    truth = {}
    for tid, text in labels.items():
        try:
            truth[tid] = parse_key(text)
        except ValueError:
            continue
    jobs = [(t, str(cache / "audio" / f"{t}.mp3")) for t in sorted(truth)
            if split in ("all", split_of(t)) and (cache / "audio" / f"{t}.mp3").exists()]
    with ProcessPoolExecutor(workers) as pool:
        got = dict(pool.map(_read, jobs, chunksize=4))
    rows = {t: r for t, r in got.items() if "key" in r}
    rel = {t: relation(parse_key(r["key"]), truth[t]) for t, r in rows.items()}
    n = len(rows)
    counts = {k: sum(1 for v in rel.values() if v == k) for k in WEIGHTS}
    rescued = sum(1 for t, r in rows.items() if rel[t] != "exact" and r["alternative"] and parse_key(r["alternative"]) == truth[t])
    by_conf = {}
    for band in ("high", "medium", "low"):
        b = [t for t, r in rows.items() if r["confidence"] == band]
        by_conf[band] = {"tracks": len(b), "exact": round(sum(rel[t] == "exact" for t in b) / len(b), 3) if b else None}
    majors = [t for t in rows if truth[t][1]]
    summary = {
        "trackcard_version": __version__, "split": split, "tracks": n, "unreadable": len(got) - n,
        "exact": round(counts["exact"] / n, 3), "weighted": round(sum(WEIGHTS[v] for v in rel.values()) / n, 3),
        "errors": {k: round(counts[k] / n, 3) for k in WEIGHTS if k != "exact"},
        "first_or_also_likely": round((counts["exact"] + rescued) / n, 3),
        "also_likely_shown": round(sum(1 for r in rows.values() if r["alternative"]) / n, 3),
        "by_confidence": by_conf,
        "major_tracks": {"share": round(len(majors) / n, 3),
                         "exact": round(sum(rel[t] == "exact" for t in majors) / max(len(majors), 1), 3),
                         "answered_major": round(sum(parse_key(r["key"])[1] for r in rows.values()) / n, 3)},
    }
    print(json.dumps(summary, indent=2))
    if out:
        out.write_text(json.dumps({"summary": summary, "tracks": rows}, indent=1, sort_keys=True))
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--cache", required=True)
    r = sub.add_parser("run")
    r.add_argument("--cache", required=True)
    r.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--out", type=Path, default=None, help="Write every track's answer here (outside the repository).")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(cache_dir(a.cache))
    else:
        run(cache_dir(a.cache), a.split, a.workers, a.out)


if __name__ == "__main__":
    main()
