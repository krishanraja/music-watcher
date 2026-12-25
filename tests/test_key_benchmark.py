"""The key method's own promises, and the benchmark tool (tools/key_benchmark.py). No audio is downloaded here."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from trackcard import key as K

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("key_benchmark", REPO / "tools" / "key_benchmark.py")
kb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kb)


def test_the_lean_to_minor_orders_keys_but_never_makes_a_tie():
    clear_major = K.key_from_chroma(K.EDM_MAJOR ** 2)
    assert clear_major.name == "C major" and clear_major.alternative is None
    # a profile that is exactly as major as it is minor: the lean puts minor first and says the major is close
    torn = K.key_from_chroma(K.EDM_MAJOR + K.EDM_MINOR)
    assert torn.name == "C minor" and torn.alternative == "C major" and "same tonic" in torn.alternative_reason
    assert K.key_scores(K.EDM_MINOR)[(0, False)] == pytest.approx(1 + K.MINOR_LEAN)


def test_every_key_is_found_from_its_own_profile():
    for p in range(12):
        assert K.key_from_chroma(np.roll(K.EDM_MAJOR, p)).name == f"{K.PITCHES[p]} major"
        assert K.key_from_chroma(np.roll(K.EDM_MINOR, p)).name == f"{K.PITCHES[p]} minor"


def test_a_fifth_away_and_close_is_named_as_also_likely():
    d_minor_leaning_on_a = np.roll(K.EDM_MINOR, 2) + 0.75 * np.roll(K.EDM_MINOR, 9)
    k = K.key_from_chroma(d_minor_leaning_on_a)
    assert {k.name, k.alternative} == {"D minor", "A minor"} and "a fifth apart" in k.alternative_reason


def test_relations_are_named_in_a_producers_words():
    assert K.related((2, False), (9, False)) == "a fifth apart" and K.related((2, False), (7, False)) == "a fifth apart"
    assert K.related((0, True), (9, False)) == "relative major and minor" == K.related((9, False), (0, True))
    assert K.related((0, True), (0, False)) == "the same tonic, major against minor"
    assert K.related((0, True), (1, True)) is None


def test_the_pitch_profile_puts_a_notes_energy_on_that_note():
    sr = 22050
    t = np.arange(sr * 6) / sr
    a440 = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    prof = K.pitch_profile(a440, sr)
    assert prof.shape == (12,) and int(np.argmax(prof)) == K.PITCHES.index("A") and prof.sum() == pytest.approx(1, abs=0.05)
    flat = (0.3 * np.sin(2 * np.pi * 440 * 2 ** (-0.3 / 12) * t)).astype(np.float32)  # 30 cents flat: still an A
    assert int(np.argmax(K.pitch_profile(flat, sr))) == K.PITCHES.index("A")


def test_the_benchmark_scores_as_mirex_does_and_splits_the_same_way_every_time():
    d_min, ref = (2, False), (2, False)
    assert kb.relation(d_min, ref) == "exact" and kb.relation((9, False), ref) == "fifth" == kb.relation((7, False), ref)
    assert kb.relation((5, True), ref) == "relative" and kb.relation((2, True), ref) == "parallel"
    assert kb.relation((0, True), (9, False)) == "relative" and kb.relation((3, True), ref) == "other"
    assert kb.WEIGHTS == {"exact": 1.0, "fifth": 0.5, "relative": 0.3, "parallel": 0.2, "other": 0.0}
    ids = [str(n) for n in range(1000)]
    assert [kb.split_of(i) for i in ids] == [kb.split_of(i) for i in ids]
    assert 450 < sum(kb.split_of(i) == "dev" for i in ids) < 550


def test_the_benchmark_refuses_a_cache_inside_the_repository(tmp_path):
    with pytest.raises(SystemExit):
        kb.cache_dir(str(REPO / "bench-cache"))
    assert kb.cache_dir(str(tmp_path / "gs")) == (tmp_path / "gs").resolve()


def test_the_published_numbers_are_the_recorded_ones():
    """docs/KEY_BENCHMARK.md may only quote what docs/key-benchmark.json records, and the test half must beat the old method."""
    rec = json.loads((REPO / "docs" / "key-benchmark.json").read_text())
    doc = (REPO / "docs" / "KEY_BENCHMARK.md").read_text()
    new, old = rec["test"]["new"], rec["test"]["old"]
    assert new["tracks"] == old["tracks"] > 250 and new["exact"] > old["exact"] and new["weighted"] > old["weighted"]
    for which in ("dev", "test"):
        for method in ("old", "new"):
            r = rec[which][method]
            for field in ("exact", "weighted"):
                assert f"{r[field]:.1%}" in doc, (which, method, field, f"{r[field]:.1%}")
    assert rec["method"]["minor_lean"] == K.MINOR_LEAN and rec["method"]["also_likely_margin"] == K.ALT_MARGIN
