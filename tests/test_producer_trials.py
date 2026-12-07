"""The producer's battle test (trials.py), its ledger, and the measurements it reads (measure.py). Offline."""
import asyncio
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from click.testing import CliRunner

from trackcard.cli import main
from trackcard.producer import measure, trials
from trackcard.producer.contracts import ProducerError

REPO = Path(__file__).resolve().parents[1]
SR = measure.SR


def tone(freqs, seconds, sr=SR):
    t = np.arange(int(seconds * sr)) / sr
    return sum(0.2 * np.sin(2 * np.pi * f * t) for f in freqs).astype("float32")


def motif(seconds_per_chord=0.5, shift=0):
    k = 2 ** (shift / 12)
    chords = [(261.6, 329.6, 392.0), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (196.0, 246.9, 293.7)]
    return np.concatenate([tone([f * k for f in c], seconds_per_chord) for c in chords * 3])


# ---------------------------------------------------------------- the board and the ledger

def test_board_starts_at_t0_and_follows_dependencies(tmp_path):
    b = trials.board(tmp_path)
    assert b["next"]["id"] == "T0" and b["passed"] == 0 and b["total"] == len(trials.TRIALS)
    trials.record(tmp_path, "T0", "pass", {"tests_failed": "0", "brain_checks_ok": "true"}, "", "claude",
                  today="2026-12-07")
    b = trials.board(tmp_path)
    assert b["next"]["id"] == "T1" and "T2" in b["also_ready"]  # T2 does not wait for a brief
    assert "T3" not in b["also_ready"]  # T3 waits on T2
    trials.record(tmp_path, "T2", "fail", {"retry_charged": "1 call"}, "not idempotent", "claude")
    row = next(r for r in trials.board(tmp_path)["trials"] if r["id"] == "T2")
    assert row["status"] == "fail" and "T3" not in trials.board(tmp_path)["also_ready"]


@pytest.mark.parametrize("args,code", [
    (("T99", "pass", {"x": "1"}), "trial_unknown"),
    (("T0", "great", {"tests_failed": "0"}), "verdict_invalid"),
    (("T0", "pass", {"vibes": "good"}), "measure_unknown"),
    (("T0", "pass", {}), "measure_unknown"),
])
def test_a_record_must_name_a_trial_its_measures_and_a_verdict(tmp_path, args, code):
    with pytest.raises(ProducerError) as e:
        trials.record(tmp_path, *args, "", "claude")
    assert e.value.code == code
    assert not (tmp_path / trials.LEDGER).exists()


@pytest.mark.parametrize("note", ["sent to someone@example.com", "https://drive.google.com/file/d/abcdefghijk",
                                  "soundcloud.com/x/y/s-AbCdEf"])
def test_the_public_ledger_refuses_private_values(tmp_path, note):
    with pytest.raises(ProducerError) as e:
        trials.record(tmp_path, "T0", "pass", {"tests_failed": "0"}, note, "krish")
    assert e.value.code == "private_value_in_record"


def test_every_trial_and_measure_is_in_the_plan_doc():
    doc = (REPO / "docs/producer/BATTLE_TEST.md").read_text()
    for t in trials.TRIALS:
        assert f"### {t['id']}. {t['title']}" in doc
        for m in t["measures"]:
            assert f"`{m['name']}`" in doc, (t["id"], m["name"])


def test_the_committed_ledger_is_valid():
    p = REPO / trials.LEDGER
    for line in p.read_text().splitlines() if p.exists() else []:
        row = json.loads(line)
        t = trials.BY_ID[row["trial"]]
        assert row["verdict"] in trials.VERDICTS and set(row["measures"]) <= {m["name"] for m in t["measures"]}


# ---------------------------------------------------------------- measurement

def test_region_change_is_near_silent_outside_a_precise_edit():
    src = tone([220, 330], 12)
    cand = src.copy()
    a, b = int(4 * SR), int(8 * SR)
    cand[a:b] = tone([300, 450], 4)
    late = np.concatenate([np.zeros(int(0.05 * SR), dtype="float32"), cand]) * 0.5  # 50 ms late and 6 dB down
    r = measure.region_change(src, late, 4.0, 8.0)
    assert r["outside_change_db"] <= -30 and r["inside_change_db"] >= -10
    assert r["alignment_offset_s"] == pytest.approx(0.05, abs=0.002) and r["gain_db"] == pytest.approx(6.0, abs=0.5)


def test_region_change_reports_a_whole_song_rewrite():
    src, other = tone([220, 330], 12), tone([247, 370], 12)
    assert measure.region_change(src, other, 4.0, 8.0)["outside_change_db"] > -10


def test_region_must_lie_inside_the_audio():
    src = tone([220], 5)
    for start, end in ((3.0, 2.0), (-1.0, 2.0), (2.0, 9.0)):
        with pytest.raises(ProducerError) as e:
            measure.region_change(src, src, start, end)
        assert e.value.code == "region_invalid"


def test_chroma_similarity_finds_the_idea_inside_a_longer_transposed_candidate():
    idea = motif()
    noise = (np.random.default_rng(0).standard_normal(int(4 * SR)) * 0.05).astype("float32")
    cand = np.concatenate([noise, motif(shift=2), noise])
    sim, shift = measure.chroma_similarity(idea, cand)
    unrelated, _ = measure.chroma_similarity(idea, tone([233.1, 277.2], 10))
    assert shift == 2 and sim > 0.9 and sim > unrelated + 0.1


def test_compare_via_the_cli_prints_numbers_and_no_paths(tmp_path):
    sf.write(tmp_path / "idea.wav", motif(), SR)
    sf.write(tmp_path / "cand.wav", np.concatenate([motif(), motif()]), SR)
    r = CliRunner().invoke(main, ["produce", "compare", str(tmp_path / "idea.wav"), str(tmp_path / "cand.wav"),
                                  "--no-cards"])
    assert r.exit_code == 0, r.output
    out = json.loads(r.output)
    assert out["chroma_similarity"] > 0.9 and out["chroma_shift_semitones"] == 0 and str(tmp_path) not in r.output
    bad = CliRunner().invoke(main, ["produce", "compare", str(tmp_path / "nope.wav"), str(tmp_path / "cand.wav")])
    assert bad.exit_code == 2 and "error: file_not_found" in bad.output


# ---------------------------------------------------------------- every session is told

def test_cli_record_then_board(tmp_path):
    r = CliRunner()
    out = r.invoke(main, ["produce", "record", "T0", "--verdict", "pass", "--measure", "tests_failed=0",
                          "--measure", "brain_checks_ok=true", "--by", "claude", "--repo", str(tmp_path)])
    assert out.exit_code == 0, out.output
    board = json.loads(r.invoke(main, ["produce", "trials", "--repo", str(tmp_path)]).output)
    assert board["passed"] == 1 and board["next"]["id"] == "T1"
    bad = r.invoke(main, ["produce", "record", "T0", "--verdict", "pass", "--measure", "nonsense", "--by", "claude",
                          "--repo", str(tmp_path)])
    assert bad.exit_code == 2 and "error: measure_unknown" in bad.output


def test_every_context_read_carries_the_battle_test(monkeypatch):
    from trackcard.mcp_server import INSTRUCTIONS, call_tool, server

    monkeypatch.setenv("TRACKCARD_REPO", str(REPO))
    out = json.loads(asyncio.run(call_tool("read_production_context", {"actor": "krish"}))[0].text)
    bt = out["battle_test"]
    assert bt["plan_doc"] == "docs/producer/BATTLE_TEST.md" and "exact yes" in bt["rule"]
    assert bt["next"] is None or {"id", "claim", "spend", "measures"} <= set(bt["next"])
    assert "snapshot_sha256" in out and "battle_test" not in json.dumps(out["taste"])
    assert server.instructions == INSTRUCTIONS and "read_production_context" in INSTRUCTIONS
    assert "BATTLE_TEST.md" in (REPO / "AGENTS.md").read_text()
