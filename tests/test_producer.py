"""The private producer (src/trackcard/producer): context, plan, policy, import and decision, offline.

Every fixture is synthetic. The brief is written by the engine's own writer (trackcard.engine.brief.project_brief)
from the template card, so these tests read a real v1 brief, not a hand-made imitation. The brains are copies of this
repository's: Krish has accepted rules, Calvin has only pending proposals.
"""
import asyncio
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from click.testing import CliRunner

from engine_helpers import card, make_clone
from trackcard.cli import main
from trackcard.engine import privacy
from trackcard.engine.brief import project_brief
from trackcard.producer import assets, capabilities, context, planner, policy, service
from trackcard.producer.contracts import BRIEF_V1_FIELDS, ProducerError, canonical_hash, project

SECRET_HANDLE = "suno-clip-SENTINEL-7f3e2a"
SECRET_URL = "https://cdn.example.com/signed/abc?X-Amz-Signature=SENTINELSIG"


def _git(cwd, *args):
    who = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": ""}
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env={**os.environ, **who})


def make_repo(tmp_path, *, commit=True):
    clone = make_clone(tmp_path)
    cards = clone / "engine" / "productions" / "cards"
    cards.mkdir(parents=True)
    (cards / "v1.trackcard.json").write_text(json.dumps(card("v1"), indent=2))
    proj = {"title": "Sunrise", "versions": {"v1": {"date": "2026-11-13", "date_source": "drive_btime",
                                                    "status": "measured", "source_name": "Sunrise.wav", "by": "krish",
                                                    "note": ""}}}
    _, data = project_brief("sunrise", proj, cards, [], [])
    out = clone / "engine" / "productions" / "sunrise"
    out.mkdir(parents=True)
    (out / "brief.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    if commit:
        _git(clone, "init", "-q", "-b", "main")
        _git(clone, "add", "-A")
        _git(clone, "commit", "-q", "-m", "fixture")
    return clone


@pytest.fixture
def repo(tmp_path):
    return make_repo(tmp_path)


@pytest.fixture
def roots(tmp_path, repo, monkeypatch):
    state, media = tmp_path / "private" / "state", tmp_path / "private" / "media"
    monkeypatch.setenv("MUSIC_PRODUCER_STATE_DIR", str(state))
    monkeypatch.setenv("MUSIC_PRODUCER_MEDIA_DIR", str(media))
    monkeypatch.setenv("ENGINE_CONFIG", str(tmp_path / "no-engine.json"))
    monkeypatch.delenv("MUSIC_PRODUCER_OWNER", raising=False)
    return assets.ProducerRoots.from_env(repo)


def wav(path, seconds=1.0):
    t = np.linspace(0, seconds, int(22050 * seconds), endpoint=False)
    sf.write(path, (0.1 * np.sin(2 * np.pi * 220 * t)).astype("float32"), 22050)
    return path


def intent(**kw):
    base = {"actor": "krish", "project": "sunrise", "intent_kind": "develop_idea_audio",
            "words": "darker, more driving, keep the piano recognisable", "changes": ["darker", "more driving"],
            "preserve": ["recognisable piano motif"], "preservation_class": "reinterpretation_allowed",
            "source_asset_sha256": "a" * 64, "treatments": [{"label": "A", "style": "dark driving progressive house",
                                                              "audio_influence": 0.7}]}
    base.update(kw)
    return base


FIX = context.FixtureResolver()


# ---------------------------------------------------------------- 1. the v1 brief is unchanged

def test_v1_brief_fields_and_output_are_unchanged(tmp_path):
    cards = tmp_path / "cards"
    cards.mkdir()
    (cards / "v1.trackcard.json").write_text(json.dumps(card("v1")))
    proj = {"title": "Sunrise", "versions": {"v1": {"date": "2026-11-13", "date_source": "drive_btime",
                                                    "status": "measured", "source_name": "S.wav"}}}
    a = project_brief("sunrise", proj, cards, [], [])
    b = project_brief("sunrise", proj, cards, [], [])
    assert a == b and set(a[1]) == BRIEF_V1_FIELDS and a[1]["schema_version"] == 1
    context.validate_brief_v1(a[1])


def test_snapshot_keeps_uncertainty_and_never_fills_a_grid(repo):
    brief_path = repo / "engine/productions/sunrise/brief.json"
    b = json.loads(brief_path.read_text())
    b["context"]["tempo"]["bpm"] = None
    b["context"]["drops"] = None
    b["gaps_partial"] = "measured without stems: drum, bass and harmony gaps not checked"
    brief_path.write_text(json.dumps(b))
    snap = context.snapshot(repo, "krish", "sunrise", resolver=FIX)
    m = snap["musical"]
    assert m["tempo"]["bpm"] is None and m["drops"] is None and m["beats_per_bar_assumed"] == 4
    assert {"tempo_unavailable", "stems_unavailable"} <= set(snap["missing"])
    with pytest.raises(ProducerError) as e:
        planner.prepare(intent(intent_kind="edit_section", target_candidate_ids=["cand-" + "0" * 16],
                               range={"start_bar": 1, "end_bar": 9}, source_asset_sha256=None), snap)
    assert e.value.code == "grid_unavailable"


# ---------------------------------------------------------------- 2. taste stays attributable

def test_calvins_pending_proposals_never_become_rules(repo):
    calvin = context.accepted_claims(repo, "calvin")
    assert calvin["accepted"] == [] and calvin["pending_excluded"] >= 1 and calvin["decider"] == "Calvin"
    krish = context.accepted_claims(repo, "krish")
    assert krish["accepted"] and all(c["owner"] == "krish" and c["decider"] == "Krish" for c in krish["accepted"])
    snap = context.snapshot(repo, "calvin", "sunrise", resolver=FIX)
    plan = planner.prepare(intent(actor="calvin"), snap)
    assert plan["style_rules"] == []  # Krish's accepted rules never appear under Calvin
    assert "no_accepted_rules" in plan["context"]["missing"]  # explicit intent still plans with an empty brain
    pending = {json.loads(line)["id"] for line in (repo / "taste/calvin/brain/claims.jsonl").read_text().splitlines()}
    assert not pending & {r["claim_id"] for r in plan["style_rules"]}
    with pytest.raises(ProducerError) as e:
        planner.prepare(intent(actor="calvin"), context.snapshot(repo, "krish", "sunrise", resolver=FIX))
    assert e.value.code == "actor_not_authorized"
    with pytest.raises(ProducerError) as e:
        context.accepted_claims(repo, "someone")
    assert e.value.code == "actor_unknown"


def test_a_tampered_accepted_claim_is_refused(repo):
    p = repo / "taste/brain/claims.jsonl"
    rows = [json.loads(line) for line in p.read_text().splitlines()]
    acc = next(r for r in rows if r["status"] == "accepted")
    acc["text"] += " (edited)"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(ProducerError) as e:
        context.accepted_claims(repo, "krish")
    assert e.value.code == "claim_tampered"


# ---------------------------------------------------------------- 3. missing JSON and stale sources

@pytest.mark.parametrize("content,code", [(None, "brief_unavailable"), ("{not json", "brief_invalid"),
                                          ('{"project": "sunrise"}', "brief_invalid")])
def test_missing_or_invalid_brief_blocks_preparation(repo, content, code):
    p = repo / "engine/productions/sunrise/brief.json"
    if content is None:
        p.unlink()
    else:
        p.write_text(content)
    with pytest.raises(ProducerError) as e:
        context.snapshot(repo, "krish", "sunrise", resolver=FIX)
    assert e.value.code == code


def test_stale_sources_invalidate_a_saved_plan(repo, roots):
    out = service.prepare_plan(repo, intent(), resolver=FIX, roots=roots)
    pid = out["plan"]["plan_id"]
    assert service.check_plan(repo, pid, resolver=FIX, roots=roots)["revalidation"]["valid"]
    p = repo / "engine/productions/sunrise/brief.json"
    p.write_text(p.read_text().replace('"Sunrise"', '"Sunrise!"'))
    chk = service.check_plan(repo, pid, resolver=FIX, roots=roots)
    assert chk["revalidation"]["drift"] == ["brief_changed"] and chk["revalidation"]["state"] == "invalidated"
    assert "plan_invalidated" in chk["verdict"]["reasons"] and not chk["verdict"]["dispatchable"]
    later = service.check_plan(repo, pid, resolver=context.FixtureResolver(commit="1" * 40), roots=roots)
    assert "source_commit_changed" in later["revalidation"]["drift"]
    (repo / "taste/APPROVED.md").write_text("edited\n")
    assert "approved_doc_changed" in service.check_plan(repo, pid, resolver=FIX, roots=roots)["revalidation"]["drift"]


# ---------------------------------------------------------------- 4. nothing unknown or unapproved can dispatch

def test_unknown_cost_and_missing_grant_cannot_dispatch(repo):
    plan = planner.prepare(intent(), context.snapshot(repo, "krish", "sunrise", resolver=FIX))
    v = policy.verdict(plan)
    assert plan["state"] == "prepared_blocked" and not v["dispatchable"]
    assert {"cost_unknown", "approval_missing"} <= set(v["reasons"])
    assert plan["budget"]["cost_bound_verified"] is False and plan["upload_permission"] == "required"
    gen = [o for o in plan["operations"] if o["tool"] == "audio-covers-create"]
    assert gen and gen[0]["args"]["controls"] == {"audio_influence": 0.7}
    assert gen[0]["preservation_class"] == "reinterpretation_allowed"


def test_model_authored_approval_confers_nothing(repo):
    snap = context.snapshot(repo, "krish", "sunrise", resolver=FIX)
    plan = planner.prepare(intent(approved=True, approval_grant_id="grant-1"), snap)
    assert "model_authored_approval" in plan["blockers"] and plan["approval_grant_id"] is None
    v = policy.verdict(plan, grant={"approved": True, "plan_sha256": plan["plan_sha256"]})
    assert not v["dispatchable"] and {"model_authored_approval", "grant_untrusted"} <= set(v["reasons"])
    forged = policy.ApprovalGrant(issuer="model", actor="krish", plan_sha256=plan["plan_sha256"],
                                  op_ids=tuple(o["op_id"] for o in plan["operations"]))
    assert "grant_untrusted" in policy.verdict(plan, forged)["reasons"]


def test_unresolved_arguments_and_exact_retention_block(repo):
    snap = context.snapshot(repo, "krish", "sunrise", resolver=FIX)
    plan = planner.prepare(intent(treatments=[{"label": "A"}]), snap)
    cover = next(o for o in plan["operations"] if o["tool"] == "audio-covers-create")
    assert cover["unresolved"] == ["style"] and "unresolved_argument" in cover["blockers"]
    exact = planner.prepare(intent(preservation_class="exact_source_audio_retained"), snap)
    assert any("preservation_unsupported" in o["blockers"] for o in exact["operations"])
    with pytest.raises(ProducerError) as e:
        planner.prepare(intent(treatments=[{}, {}, {}]), snap)
    assert e.value.code == "too_many_treatments"


def test_catalogue_denies_public_links_and_unlisted_tools():
    assert capabilities.refusal("splice", "share_stack") == "op_denied"
    assert capabilities.refusal("splice", "prompt_to_stack", {"generate_public_url": True}) == "public_link_denied"
    assert capabilities.refusal("suno", "account-upgrade") == "op_denied"
    assert capabilities.refusal("suno", "some-new-tool") == "op_not_allowlisted"
    assert capabilities.refusal("suno", "audio-download", {"confirm": True}) == "download_confirm_not_preparable"
    assert capabilities.refusal("suno", "audio-create", {"max_mode": True}) == "max_mode_needs_explicit_request"
    assert capabilities.refusal("splice", "describe_a_sound", {"query": "bass"}) is None
    assert all(not e["behavior_tested"] for e in capabilities.EVIDENCE.values())
    assert capabilities.CATALOGUE["soundverse"]["trial"] == "deferred_edit_lane"


def test_providers_doc_lists_every_catalogued_tool():
    doc = (Path(__file__).resolve().parents[1] / "docs/producer/PROVIDERS.md").read_text()
    for provider, entry in capabilities.CATALOGUE.items():
        for tool in [*entry["ops"], *capabilities.DENIED[provider]]:
            assert f"`{tool}`" in doc, f"{provider} {tool} is missing from docs/producer/PROVIDERS.md"


def test_idempotency_keys_are_deterministic_and_follow_the_plan(repo):
    snap = context.snapshot(repo, "krish", "sunrise", resolver=FIX)
    a = planner.prepare(intent(), snap)
    b = planner.prepare(intent(), snap)
    c = planner.prepare(intent(treatments=[{"label": "A", "style": "brighter"}]), snap)
    key = lambda p: next(o["idempotency_key"] for o in p["operations"] if o["tool"] == "audio-covers-create")
    assert key(a) == key(b) and key(a) != key(c) and key(a).startswith("mw-")
    assert a["plan_sha256"] == b["plan_sha256"]  # created_at differs; the semantic hash does not


def test_splice_route_uses_the_briefs_measured_gap_and_is_free(repo):
    snap = context.snapshot(repo, "krish", "sunrise", resolver=FIX)
    plan = planner.prepare(intent(intent_kind="find_layer", gap_index=0, source_asset_sha256=None,
                                  treatments=[]), snap)
    op = plan["operations"][0]
    assert op["provider"] == "splice" and op["tool"] == "describe_a_sound" and op["side_effect"] == "read_free"
    assert op["args"] == snap["gaps"][0]["splice"]["args"]
    v = policy.verdict(plan)
    assert plan["state"] == "prepared_read_only" and v["dispatchable"] and not v["needs_grant"]


def test_section_edit_names_the_precise_soundverse_route_but_never_dispatches_it(repo):
    snap = context.snapshot(repo, "krish", "sunrise", resolver=FIX)
    plan = planner.prepare(intent(intent_kind="edit_section", source_asset_sha256=None,
                                  target_candidate_ids=["cand-" + "1" * 16], range={"start_bar": 33, "end_bar": 41},
                                  instrumental=True, treatments=[{"description": "calmer bass", "style": "deep house"}]),
                           snap)
    op = plan["operations"][0]
    assert op["precision"] == "natural_language_only" and op["range"]["basis"] == "bars"
    bpm, bar1 = snap["musical"]["tempo"]["bpm"], snap["musical"]["bar1_s"]
    assert op["range"]["start_s"] == round(bar1 + 32 * 4 * 60 / bpm, 3)
    alt = plan["alternatives"][0]
    assert alt["provider"] == "soundverse" and alt["precision"] == "explicit_range"
    assert "provider_trial_deferred" in alt["blockers"]


# ---------------------------------------------------------------- 5, 6, 8. import, roots, decisions

def test_roots_may_not_overlap_the_checkout_or_engine_cleanup(tmp_path, repo, monkeypatch):
    monkeypatch.setenv("ENGINE_CONFIG", str(tmp_path / "no-engine.json"))
    ok = tmp_path / "ok"
    for bad in (repo / "private", repo, tmp_path):  # inside, equal, and containing the checkout
        with pytest.raises(ProducerError) as e:
            assets.ProducerRoots.checked(bad / "state", ok / "media", repo) if bad != tmp_path else \
                assets.ProducerRoots.checked(bad, ok / "media", repo)
        assert e.value.code == "root_overlap"
    work = tmp_path / "engine-work"
    cfg = tmp_path / "engine.json"
    cfg.write_text(json.dumps({"clone": str(repo), "work_dir": str(work), "state_dir": str(tmp_path / "eng-state")}))
    monkeypatch.setenv("ENGINE_CONFIG", str(cfg))
    with pytest.raises(ProducerError) as e:
        assets.ProducerRoots.checked(work / "producer", ok / "media", repo)
    assert e.value.code == "root_overlap"
    assert assets.ProducerRoots.checked(ok / "state", ok / "media", repo).state == (ok / "state").resolve()


def test_manual_import_keeps_lineage_and_claims_no_provider_execution(tmp_path, repo, roots):
    out = service.prepare_plan(repo, intent(), resolver=FIX, roots=roots)
    plan = assets.load(roots, "plans", out["plan"]["plan_id"], "ProductionPlan", "plan_not_found")
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    f = wav(inbox / "take A.wav")
    before = f.read_bytes()
    rec = assets.import_candidate(roots, f, inbox, plan, "op-3", "manual", "rendered by hand", "full",
                                  provider_handle=SECRET_HANDLE)
    assert f.read_bytes() == before  # the original stays, untouched
    assert rec["parent"]["plan_id"] == plan["plan_id"] and rec["parent"]["op_id"] == "op-3"
    assert rec["parent"]["parent_asset_sha256s"] == ["a" * 64]
    assert rec["provider_execution_verified"] is False and rec["cost_verified"] is False and rec["dispatch"] == "manual"
    assert rec["media"]["duration_s"] == pytest.approx(1.0, abs=0.01) and rec["media"]["channels"] == 1
    assert (roots.media / f"{rec['media']['sha256']}.wav").read_bytes() == before
    for bad, code in ((tmp_path / "elsewhere.wav", "path_outside_allowed_root"),):
        wav(bad)
        with pytest.raises(ProducerError) as e:
            assets.import_candidate(roots, bad, inbox, plan, "op-3", "manual", "x", "full")
        assert e.value.code == code
    (inbox / "escape.wav").symlink_to(tmp_path / "elsewhere.wav")
    with pytest.raises(ProducerError) as e:
        assets.import_candidate(roots, inbox / "escape.wav", inbox, plan, "op-3", "manual", "x", "full")
    assert e.value.code == "path_outside_allowed_root"
    (inbox / "noise.wav").write_bytes(b"not audio at all")
    with pytest.raises(ProducerError) as e:
        assets.import_candidate(roots, inbox / "noise.wav", inbox, plan, "op-3", "manual", "x", "full")
    assert e.value.code == "media_unreadable"


def test_decisions_need_the_configured_owner_and_never_touch_taste(tmp_path, repo, roots, monkeypatch):
    out = service.prepare_plan(repo, intent(), resolver=FIX, roots=roots)
    plan = assets.load(roots, "plans", out["plan"]["plan_id"], "ProductionPlan", "plan_not_found")
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    rec = assets.import_candidate(roots, wav(inbox / "a.wav"), inbox, plan, "op-3", "manual", "x", "full")
    taste_before = {p: p.read_bytes() for p in (repo / "taste").rglob("*") if p.is_file()}
    with pytest.raises(ProducerError) as e:
        assets.record_decision(roots, rec["candidate_id"], "keep", "krish")
    assert e.value.code == "owner_not_configured"
    monkeypatch.setenv("MUSIC_PRODUCER_OWNER", "krish")
    with pytest.raises(ProducerError) as e:
        assets.record_decision(roots, rec["candidate_id"], "keep", "calvin")
    assert e.value.code == "actor_not_authorized"
    with pytest.raises(ProducerError):
        assets.record_decision(roots, rec["candidate_id"], "refine", "krish")  # refine needs the change wanted
    d = assets.record_decision(roots, rec["candidate_id"], "reject", "krish", "too busy")
    assert d["taste_effect"] == "none" and d["scope"] == "project"
    assert {p: p.read_bytes() for p in (repo / "taste").rglob("*") if p.is_file()} == taste_before


# ---------------------------------------------------------------- 7. safe projections

def test_projections_carry_no_private_values_or_raw_errors(tmp_path, repo, roots):
    out = service.prepare_plan(repo, intent(), resolver=FIX, roots=roots)
    plan = assets.load(roots, "plans", out["plan"]["plan_id"], "ProductionPlan", "plan_not_found")
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    rec = assets.import_candidate(roots, wav(inbox / "a.wav"), inbox, plan, "op-3", "suno", SECRET_URL, "full",
                                  provider_handle=SECRET_HANDLE)
    stored = (roots.state / "candidates" / f"{rec['candidate_id']}.json").read_text()
    assert SECRET_HANDLE in stored  # kept privately, where a later step can use it
    shown = json.dumps(project(rec)) + json.dumps(out)
    assert SECRET_HANDLE not in shown and str(tmp_path) not in shown and "private" not in project(rec)
    assert privacy.scan(json.dumps(out)) == []
    try:
        raise ProducerError("this is not a code /home/secret")
    except ProducerError as e:
        assert e.code == "unexpected_error" and "/home" not in str(e)


def test_canonical_hash_ignores_timestamps_only():
    a = {"kind": "X", "created_at": "2026-12-07T10:00:00+00:00", "v": 1, "nested": {"observed_at": "t1", "w": 2}}
    b = {**a, "created_at": "2027-01-01T00:00:00+00:00", "nested": {"observed_at": "t2", "w": 2}}
    assert canonical_hash(a) == canonical_hash(b) != canonical_hash({**a, "v": 2})


# ---------------------------------------------------------------- 9. end to end through the CLI and MCP

def test_end_to_end_through_cli_and_mcp_without_network(tmp_path, repo, roots, monkeypatch):
    import socket

    from trackcard.mcp_server import call_tool

    def no_network(*a, **k):
        raise AssertionError("the producer opened a network connection")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    monkeypatch.setenv("TRACKCARD_REPO", str(repo))
    monkeypatch.setenv("MUSIC_PRODUCER_OWNER", "krish")
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    monkeypatch.setenv("MUSIC_PRODUCER_IMPORT_ROOT", str(inbox))
    idea = wav(inbox / "piano idea.wav", 2.0)
    (tmp_path / "intent.json").write_text(json.dumps(intent(source_asset_sha256=None)))
    r = CliRunner()

    ctx = r.invoke(main, ["produce", "context", "--actor", "krish", "--project", "sunrise"])
    assert ctx.exit_code == 0, ctx.output
    snap = json.loads(ctx.output)
    assert snap["source"]["resolver"] == "local_checkout" and len(snap["source"]["commit"]) == 40

    made = r.invoke(main, ["produce", "plan", str(tmp_path / "intent.json"), "--source", str(idea)])
    assert made.exit_code == 0, made.output
    plan = json.loads(made.output)["plan"]
    assert plan["state"] == "prepared_blocked" and plan["context"]["source_audio_sha256"]
    assert str(idea) not in made.output

    via_mcp = json.loads(asyncio.run(call_tool("prepare_production_plan", {"intent": intent(
        source_asset_sha256=plan["context"]["source_audio_sha256"])}))[0].text)
    assert via_mcp["plan"]["plan_sha256"] == plan["plan_sha256"]
    read = json.loads(asyncio.run(call_tool("read_production_context", {"actor": "calvin", "project": "sunrise"}))[0].text)
    assert read["taste"]["accepted"] == [] and read["actor"] == "calvin"
    bad = json.loads(asyncio.run(call_tool("prepare_production_plan", {"intent": {"actor": "x"}}))[0].text)
    assert bad == {"error": "actor_unknown"}
    missing = json.loads(asyncio.run(call_tool("read_production_context", {"actor": "krish", "project": "nope"}))[0].text)
    assert missing == {"error": "brief_unavailable"}

    chk = r.invoke(main, ["produce", "check", plan["plan_id"]])
    assert chk.exit_code == 0 and json.loads(chk.output)["verdict"]["dispatchable"] is False

    take = wav(inbox / "take B.wav", 1.5)
    imp = r.invoke(main, ["produce", "import", str(take), "--plan", plan["plan_id"], "--op", "op-3", "--source",
                          "manual", "--provenance", "made by hand from the plan", "--status", "full",
                          "--provider-handle", SECRET_HANDLE])
    assert imp.exit_code == 0, imp.output
    cand = json.loads(imp.output)
    assert SECRET_HANDLE not in imp.output and cand["provider_execution_verified"] is False

    dec = r.invoke(main, ["produce", "decide", cand["candidate_id"], "keep", "--actor", "krish", "--why", "groove"])
    assert dec.exit_code == 0 and json.loads(dec.output)["taste_effect"] == "none"
    nope = r.invoke(main, ["produce", "decide", cand["candidate_id"], "keep", "--actor", "calvin"])
    assert nope.exit_code == 2 and "error: actor_not_authorized" in nope.output
