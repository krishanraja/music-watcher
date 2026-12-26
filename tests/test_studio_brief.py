"""The studio-brief skill and what it stands on: the menu, the song and sound routes, and the skill's own examples."""
import json
import re
from pathlib import Path

import pytest

from test_producer import FIX, make_repo
from trackcard.cli import produce
from trackcard.producer import context, menu, planner, policy
from trackcard.producer.contracts import ProducerError

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / ".claude/skills/studio-brief"


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    return make_repo(tmp_path_factory.mktemp("studio"))


def snap(repo, actor="krish", project="sunrise"):
    return context.snapshot(repo, actor, project, resolver=FIX)


def intents(path: Path) -> list[dict]:
    return [json.loads(b) for b in re.findall(r"```json intent\n(.*?)```", path.read_text(), re.S)]


# ---------------------------------------------------------------- the menu: only this person's own taste

def test_the_menu_offers_only_this_persons_rules_and_families():
    k, c = menu.menu(REPO, "krish"), menu.menu(REPO, "calvin")
    accepted = {x["claim_id"] for x in context.accepted_claims(REPO, "krish")["accepted"]}
    assert {r["claim_id"] for r in k["rules"]} == accepted and all(r["tags"] for r in k["rules"])
    assert c["rules"] == []  # Calvin has proposals, none accepted, and never Krish's
    assert k["families"][0]["tracks"] >= k["families"][-1]["tracks"]
    assert {f["id"] for f in k["families"]} != {f["id"] for f in c["families"]}  # each from their own graph
    assert k["starters"][-1]["label"] == "Surprise me" and len(k["directions"]) == 2


def test_every_vocabulary_signal_has_a_tag_and_every_feel_word_is_vocabulary():
    v = json.loads((REPO / "taste/brain/vocab.json").read_text())["dimensions"]
    signals = {f"{d}.{s}" for d, x in v.items() for s in (x.get("signals", x) if isinstance(x, dict) else x)}
    assert set(menu.SIGNAL_TAGS) == signals
    assert all(s in signals for axis in menu.FEEL for pole in axis["poles"] for s in pole["signals"])


def test_find_turns_a_name_into_measured_traits():
    hit = menu.find(REPO, "krish", "lane 8 knew")
    assert hit and hit[0]["bpm"] == 124.0 and hit[0]["suno_key"] == "D#m" and "measured" in hit[0]["source"]
    assert menu.find(REPO, "krish", "zzqx nobody") == [] and menu.find(REPO, "krish", "  ") == []


def test_camelot_maps_onto_sunos_key_list():
    assert len(menu.SUNO_KEY) == 24 and set(menu.SUNO_KEY.values()) == set(planner.SUNO_KEYS)
    assert menu.SUNO_KEY["8A"] == "Am" and menu.SUNO_KEY["8B"] == "C" and menu.SUNO_KEY["5A"] == "Cm"


def test_the_menu_carries_the_projects_tempo_key_and_gaps(repo):
    m = menu.menu(repo, "krish", "sunrise")
    p = m["project"]
    assert p["title"] == "Sunrise" and p["bpm"] and p["suno_key"] == "Gm" and p["key_alternative"]
    assert [g["layer"] for g in p["gaps"]] == ["bass", "fx"] and "bass loop" in m["starters"][0]["label"]


# ---------------------------------------------------------------- the song and sound routes

def test_a_sound_for_the_track_takes_its_tempo_but_not_an_uncertain_key(repo):
    p = planner.prepare({"actor": "krish", "project": "sunrise", "intent_kind": "create_sound",
                         "treatments": [{"description": "growling bass loop", "loop": True}]}, snap(repo))
    op = p["operations"][0]
    assert op["tool"] == "sounds-create" and op["args"]["tempo"] == 126 and "key" not in op["args"]
    assert any("key_confirm_needed" in n for n in op["notes"]) and op["args"]["idempotency_key"].startswith("mw-")
    assert p["budget"] == {"fixed": {"suno_credits": 2}, "unknown_cost_ops": [], "cost_bound_verified": True,
                           "currency": None}
    v = policy.verdict(p)
    assert p["state"] == "prepared_ready_for_approval" and not v["dispatchable"] and v["reasons"] == ["approval_missing"]


def test_a_song_sketch_goes_out_in_custom_mode_with_its_controls(repo):
    p = planner.prepare({"actor": "krish", "intent_kind": "create_song", "instrumental": True,
                         "treatments": [{"label": "Close", "style": "deep house", "negative_style": "vocals",
                                         "duration": 90, "variety": 1, "weirdness": 0.25, "style_influence": 0.8}]},
                        snap(repo, project=None))
    a = p["operations"][0]["args"]
    assert a["style"] == "deep house" and a["instrumental"] is True and "description" not in a
    assert a["controls"] == {"variety": 1, "weirdness": 0.25, "style_influence": 0.8}
    assert p["operations"][0]["blockers"] == ["cost_unknown"]


@pytest.mark.parametrize("kind,t,instrumental,code", [
    ("create_song", {"style": "house", "description": "a song"}, True, "request_conflict"),
    ("create_song", {"negative_style": "polka"}, True, "request_conflict"),
    ("create_song", {"style": "house", "lyrics": "la la"}, True, "request_conflict"),
    ("create_song", {"style": "house", "loop": True}, True, "request_conflict"),
    ("create_sound", {"description": "a hit", "style": "house"}, False, "request_conflict"),
    ("create_song", {"style": "house", "variety": 5}, True, "value_out_of_range"),
    ("create_song", {"style": "house", "variety": 1.5}, True, "value_out_of_range"),
    ("create_song", {"style": "house", "weirdness": 1.2}, True, "value_out_of_range"),
    ("create_song", {"style": "house", "duration": 10}, True, "value_out_of_range"),
    ("create_sound", {"description": "a hit", "key": "H"}, False, "value_out_of_range"),
    ("create_sound", {"description": "x" * 501}, False, "value_out_of_range"),
    ("create_song", {"style": "x" * 1001}, True, "value_out_of_range"),
])
def test_requests_a_provider_would_refuse_are_refused_first(repo, kind, t, instrumental, code):
    with pytest.raises(ProducerError) as e:
        planner.prepare({"actor": "krish", "intent_kind": kind, "instrumental": instrumental, "treatments": [t]},
                        snap(repo, project=None))
    assert e.value.code == code


def test_a_song_can_be_grown_from_takes_he_kept(repo):
    kept = ["cand-" + "a" * 16, "cand-" + "b" * 16]
    base = {"actor": "krish", "intent_kind": "create_song", "instrumental": True, "target_candidate_ids": kept}
    p = planner.prepare({**base, "treatments": [{"label": "A", "title": "First Light", "duration": 120, "weirdness": 0.3,
                                                 "description": "open on the heavier loop, lift into the brighter one"}]},
                        snap(repo, project=None))
    op = p["operations"][0]
    assert op["tool"] == "audio-create" and op["args"]["reference_audio_ids"] == [
        {"$ref": f"candidate:{c}.provider_handle"} for c in kept]  # the handle stays private; the plan holds a pointer
    assert op["args"]["description"].startswith("open on") and op["args"]["controls"] == {"weirdness": 0.3}
    assert "style" not in op["args"] and op["blockers"] == ["cost_unknown"] and op["unresolved"] == []
    assert op["preservation_class"] == "reinterpretation_allowed" and not policy.verdict(p)["dispatchable"]
    for bad in ({"style": "house"}, {"description": "x", "variety": 2}, {"description": "x", "style_influence": 0.5},
                {"description": "x", "lyrics": "la"}):
        with pytest.raises(ProducerError) as e:
            planner.prepare({**base, "instrumental": False, "treatments": [bad]}, snap(repo, project=None))
        assert e.value.code == "request_conflict", bad
    blank = planner.prepare({**base, "treatments": [{"label": "A"}]}, snap(repo, project=None))
    assert blank["operations"][0]["unresolved"] == ["description"]


def test_a_sung_song_without_lyrics_is_unresolved_not_guessed(repo):
    p = planner.prepare({"actor": "krish", "intent_kind": "create_song", "treatments": [{"style": "house"}]},
                        snap(repo, project=None))
    assert p["operations"][0]["unresolved"] == ["lyrics"] and p["state"] == "prepared_blocked"


def test_the_brief_keeps_rules_to_their_owner_and_links_out(repo):
    calvin = snap(repo, actor="calvin", project=None)
    with pytest.raises(ProducerError) as e:
        planner.prepare({"actor": "calvin", "intent_kind": "create_sound", "brief": {"rules_on": [
            "sound_design.growl_bass"]}, "treatments": [{"description": "a hit"}]}, calvin)
    assert e.value.code == "rule_not_accepted"
    with pytest.raises(ProducerError) as e:
        planner.prepare({"actor": "krish", "intent_kind": "create_sound", "brief": {
            "inspiration": ["https://open.spotify.com/track/abc"]}, "treatments": [{"description": "a hit"}]},
            snap(repo, project=None))
    assert e.value.code == "private_value_in_record"


# ---------------------------------------------------------------- the skill stays true to the code

def test_every_worked_example_plans_cleanly(repo):
    examples = intents(SKILL / "references/examples.md")
    assert len(examples) == 2
    for ex in examples:
        p = planner.prepare(ex, snap(repo, project=ex.get("project")))
        assert all(set(o["blockers"]) <= {"cost_unknown"} and not o["unresolved"] for o in p["operations"])
        assert "Lane 8" not in json.dumps([o["args"] for o in p["operations"]])  # names never reach Suno
    assert p["intent"]["brief"]["rules_on"] == ["mix.stereo_movement"]


def test_the_request_craft_templates_use_only_real_fields():
    for t in intents(SKILL / "references/request-craft.md"):
        assert set(t) <= planner.INTENT_KEYS and set(t.get("brief") or {}) <= planner.BRIEF_KEYS
        assert all(set(x) <= planner.TREATMENT_KEYS for x in t["treatments"])


def test_the_skill_names_only_commands_that_exist():
    text = "".join(p.read_text() for p in SKILL.rglob("*.md"))
    named = set(re.findall(r"trackcard produce ([a-z]+)", text))
    assert named and named <= set(produce.commands), named - set(produce.commands)
    assert (SKILL / "SKILL.md").read_text().startswith("---\nname: studio-brief\n")
    for link in re.findall(r"\]\((references/[^)]+)\)", (SKILL / "SKILL.md").read_text()):
        assert (SKILL / link).exists(), link
    assert "studio-brief" in (REPO / "AGENTS.md").read_text()
