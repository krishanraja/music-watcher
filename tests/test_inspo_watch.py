"""The Music Inspo watcher never writes a raw Drive id into its committed ledgers (index.csv, fetch_log.jsonl).

This repository is public and the Drive files are link-shared, so an id is a working download link."""
import importlib.util
import json
from pathlib import Path

import pytest

WATCH = Path(__file__).resolve().parents[1] / "taste" / "inspo" / "watch.py"
FAKE_ID = "1AbCdEfGhIjKlMnOpQrStUvWxYz012345"  # synthetic, shaped like a Drive file id


@pytest.fixture()
def watch(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("inspo_watch", WATCH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "REPO", tmp_path / "repo")
    monkeypatch.setattr(mod, "WORK", tmp_path / "work")
    return mod


def _ledgers(mod) -> str:
    inspo = mod.REPO / "taste" / "inspo"
    return "".join((inspo / f).read_text() for f in ("index.csv", "fetch_log.jsonl") if (inspo / f).exists())


def test_key_is_hashed_and_stable(watch):
    key = watch.drive_key("drive", FAKE_ID)
    assert key == watch.drive_key("drive", FAKE_ID)
    assert key.startswith("drive-") and FAKE_ID not in key
    assert watch.drive_key("yt", FAKE_ID) != key.replace("drive-", "")


def test_measured_skipped_and_youtube_rows_hold_no_drive_id(watch, monkeypatch):
    def fake_download(item, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"RIFF")
        return True

    def fake_measure(rec, wav, extra):
        return {**rec, "status": "measured", "duration_s": 200.0, "bpm": 124.0,
                "card": f"cards/{rec['key']}.trackcard.json"}

    monkeypatch.setattr(watch, "download", fake_download)
    monkeypatch.setattr(watch, "measure", fake_measure)
    monkeypatch.setattr(watch, "drop_text", lambda item: "https://youtu.be/abcdefghijk")

    base = {"ID": FAKE_ID, "ModTime": "2026-11-29T10:00:00.000Z"}
    results = [
        watch.process({**base, "Name": "bounce.wav", "MimeType": "audio/wav"}),
        watch.process({**base, "Name": "notes.pdf", "MimeType": "application/pdf"}),
        watch.process({**base, "Name": "link.txt", "MimeType": "text/plain"}),
    ]
    assert [r["status"] for r in results] == ["measured", "skipped", "left_for_home"]
    watch.record(results)

    text = _ledgers(watch)
    assert FAKE_ID not in text
    assert watch.drive_key("drive", FAKE_ID) in text
    for line in (watch.REPO / "taste" / "inspo" / "fetch_log.jsonl").read_text().splitlines():
        assert FAKE_ID not in json.dumps(json.loads(line))
