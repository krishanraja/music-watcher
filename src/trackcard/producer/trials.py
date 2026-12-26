"""The battle test: every claim the producer rests on, in the order it can be proven, with how to measure it.

Phase 1 shipped on evidence read from the providers' schemas, not on observed behaviour. Each trial below turns one
of those beliefs into a measured result. The definitions live here so the CLI, the MCP tools and the tests all read
the same list; results are appended to docs/producer/trials.jsonl (public: no audio, no provider ids, no account
balances, no Drive ids). `trackcard produce trials` shows the board and the next trial.

A trial that spends anything runs only after Krish's exact yes for that run: the account, the source file's sha256
and the maximum credits or tokens. Nothing here grants it.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .contracts import ProducerError

LEDGER = Path("docs/producer/trials.jsonl")
VERDICTS = ("pass", "fail", "inconclusive")

# Each measure: name (the ledger key), how (the exact way to get it), pass (the threshold, stated before the run).
TRIALS: list[dict] = [
    {
        "id": "T0",
        "title": "Offline guards hold",
        "claim": "Nothing can dispatch without a grant, taste stays attributable, private values stay private.",
        "depends_on": [],
        "spend": "none",
        "steps": ["pytest -m \"not slow\" -q", "trackcard brain check", "trackcard brain check --taste taste/calvin"],
        "measures": [
            {"name": "tests_failed", "how": "pytest summary", "pass": "0"},
            {"name": "brain_checks_ok", "how": "both brain checks print ok", "pass": "true"},
        ],
    },
    {
        "id": "T1",
        "title": "Splice search fits the brief's measured gaps",
        "claim": "The describe_a_sound arguments the brief writes for each gap return sounds in the track's key and "
                 "tempo, so Splice search can run on any brief without a person shaping the query.",
        "depends_on": ["T0"],
        "needs": "one real brief (engine/productions/<slug>/brief.json) with at least one measured gap",
        "spend": "none (search only; no download)",
        "steps": [
            "trackcard produce plan with intent_kind find_layer, one per gap (gap_index 0, 1, ...)",
            "run each plan's describe_a_sound exactly as prepared (read_free: no grant needed)",
            "for the top 5 results per gap, note key and bpm; Krish says whether any one is a sound he would use",
        ],
        "measures": [
            {"name": "fit_rate", "how": "share of top-5 results whose key is the brief's Camelot, a neighbour or the "
             "relative (or keyless), and whose bpm is within 3 of the brief's (or half/double, or a one-shot)",
             "pass": ">= 0.6"},
            {"name": "gaps_with_a_pick", "how": "gaps where Krish named at least one sound he would use", "pass": ">= 1"},
        ],
    },
    {
        "id": "T2",
        "title": "Suno pilot: cost, two outputs, idempotent retry",
        "claim": "One audio-covers-create call on an uploaded idea returns 2 candidates for a knowable credit cost, "
                 "and repeating it with the same idempotency_key returns the same clips without a second charge.",
        "depends_on": ["T0"],
        "needs": "an owned 20 to 60 s idea (WAV) that Krish agrees to upload",
        "spend": "Suno credits: one covers call (unknown until this trial), capped by Krish at approval time; "
                 "the cap covers a second charge in case the retry is not idempotent",
        "steps": [
            "trackcard produce plan <intent> --source <idea.wav> (develop_idea_audio, 1 treatment, audio_influence 0.7)",
            "Krish approves: account, the idea's sha256, maximum credits",
            "account-usage (free) -> run the plan's upload-create, upload-complete and covers-create as prepared",
            "audio-wait until both clips are ready; account-usage again",
            "repeat covers-create with the identical arguments and key; account-usage again",
            "trackcard produce import each candidate (op of the covers call) with --source suno",
        ],
        "measures": [
            {"name": "credits_per_call", "how": "account-usage before minus after the first covers call",
             "pass": "recorded and <= the approved cap"},
            {"name": "outputs_per_call", "how": "clips returned by the first call", "pass": "== 2"},
            {"name": "retry_charged", "how": "credits spent by the identical repeat", "pass": "== 0"},
            {"name": "retry_same_clips", "how": "the repeat returns the first call's clip ids", "pass": "true"},
            {"name": "seconds_to_ready", "how": "from covers-create to audio-wait done", "pass": "recorded"},
        ],
    },
    {
        "id": "T3",
        "title": "Suno's free analysis agrees with trackcard",
        "claim": "Suno audio-analysis (free) reads tempo and key closely enough to screen candidates before anything is "
                 "downloaded.",
        "depends_on": ["T2"],
        "spend": "up to 1 Suno download credit per candidate, only if audio-download says requires_credit",
        "steps": [
            "audio-analysis on both T2 clips (free)",
            "audio-download each as WAV (approve the credit if asked); trackcard analyze each",
        ],
        "measures": [
            {"name": "bpm_agree", "how": "candidates whose two bpm readings are within 1 (or half/double)",
             "pass": "2 of 2"},
            {"name": "key_agree", "how": "candidates whose two keys are the same, a Camelot neighbour or the relative",
             "pass": "2 of 2"},
        ],
    },
    {
        "id": "T4",
        "title": "audio_influence keeps the idea recognisable",
        "claim": "A higher audio_influence keeps more of the source (the piano motif) than a lower one, so 'keep the "
                 "piano recognisable' has a real control.",
        "depends_on": ["T2", "T3"],
        "spend": "Suno credits: two covers calls (price known from T2), capped at approval",
        "steps": [
            "one plan with two treatments on the same idea: audio_influence 0.3 and 0.8, same style words",
            "run both covers calls; import the 4 candidates",
            "trackcard produce compare <idea.wav> <candidate.wav> for each",
            "Krish listens to the 4 in shuffled order, blind to the setting, and says recognisable yes/no for each",
        ],
        "measures": [
            {"name": "similarity_high", "how": "mean chroma_similarity of the two 0.8 candidates", "pass": "recorded"},
            {"name": "similarity_low", "how": "mean chroma_similarity of the two 0.3 candidates", "pass": "recorded"},
            {"name": "influence_orders_similarity", "how": "similarity_high > similarity_low", "pass": "true"},
            {"name": "ear_recognisable_high", "how": "0.8 candidates Krish called recognisable", "pass": "2 of 2"},
            {"name": "ear_agrees_with_measure", "how": "Krish's yes/no ordering matches the similarity ordering",
             "pass": "true"},
        ],
    },
    {
        "id": "T5",
        "title": "Words to a keeper",
        "claim": "From Krish's own words and his accepted rules, the loop (plan, candidates, keep/reject/refine) "
                 "reaches a candidate he keeps within a few rounds.",
        "depends_on": ["T4"],
        "spend": "Suno credits: at most 3 covers calls, capped at approval",
        "steps": [
            "Krish says what he wants in his words; the plan keeps them whole and lists his accepted rules",
            "each round: one call (2 candidates), Krish decides each with trackcard produce decide",
            "refine carries his 'why' into the next round's words; stop at the first keep or after 3 rounds",
        ],
        "measures": [
            {"name": "rounds_to_keep", "how": "rounds until the first keep decision (4 if none)", "pass": "<= 3"},
            {"name": "keep_rate", "how": "keeps / candidates decided", "pass": ">= 0.17 (1 in 6)"},
        ],
    },
    {
        "id": "T6",
        "title": "How precise is a Suno section edit?",
        "claim": "A Suno edit by description (reference_audio_ids plus words) changes only the named bars. Phase 1 "
                 "labels it natural_language_only; this measures it.",
        "depends_on": ["T5"],
        "spend": "Suno credits: one audio-create call, capped at approval",
        "steps": [
            "plan edit_section on the kept candidate for an 8-bar range; run it; import the result",
            "trackcard produce compare <kept.wav> <edited.wav> --region <start_s> <end_s> (the plan's range)",
        ],
        "measures": [
            {"name": "outside_change_db", "how": "compare's outside_change_db", "pass": "<= -30 (precise)"},
            {"name": "inside_change_db", "how": "compare's inside_change_db", "pass": ">= -10 (it changed)"},
        ],
    },
    {
        "id": "T7",
        "title": "Soundverse inpaint is precise where Suno is not",
        "claim": "v5_inpaint with instrumental true regenerates only the given seconds and leaves the rest of the "
                 "track sample-close, which is why Soundverse is the precise-edit lane.",
        "depends_on": ["T6"],
        "when": "only if T6 fails its outside_change_db threshold and Krish asks for the Soundverse lane",
        "spend": "Soundverse tokens: one inpaint, capped at approval",
        "steps": [
            "the same 8-bar range on the same kept candidate (under 60 s), instrumental true, a style prompt",
            "trackcard produce compare <kept.wav> <inpainted.wav> --region <start_s> <end_s>",
            "Krish listens across both boundaries for clicks or seams",
        ],
        "measures": [
            {"name": "outside_change_db", "how": "compare's outside_change_db", "pass": "<= -30"},
            {"name": "inside_change_db", "how": "compare's inside_change_db", "pass": ">= -10"},
            {"name": "seams_heard", "how": "boundaries where Krish hears a seam", "pass": "0"},
        ],
    },
    {
        "id": "T8",
        "title": "A Splice layer closes a gap in the next bounce",
        "claim": "A sound picked in T1, put in the track, shows up as that gap closed in the engine's next brief.",
        "depends_on": ["T1"],
        "spend": "1 Splice credit per sound downloaded, each approved",
        "steps": [
            "download_asset the picked sound (approve the credit); Krish puts it in the track and bounces",
            "the engine measures the new version; read its brief's changes.gaps",
        ],
        "measures": [
            {"name": "gap_closed", "how": "the picked gap is in the new brief's closed gaps", "pass": "true"},
        ],
    },
    {
        "id": "T9",
        "title": "Finish one",
        "claim": "The producer gets one idea to a version Krish calls finished, with its lineage intact.",
        "depends_on": ["T5"],
        "spend": "as approved for the finishing steps (extension, stems, download)",
        "steps": [
            "from a kept candidate: extend or join as needed (each call approved), download the WAV",
            "trackcard produce import the final; trackcard produce decide keep with why 'finished'",
            "trackcard analyze the final for loudness",
        ],
        "measures": [
            {"name": "krish_calls_it_finished", "how": "his words", "pass": "true"},
            {"name": "lineage_to_source", "how": "the final's candidate record leads back to the source idea's sha256",
             "pass": "true"},
            {"name": "integrated_lufs", "how": "trackcard loudness", "pass": "recorded"},
        ],
    },
]

TRIALS.append({
    "id": "T10",
    "title": "A sound from a studio brief fits the track",
    "claim": "The studio-brief skill turns a few words into a Suno sounds-create request whose two takes sit in the "
             "track's key (and, for a loop, its tempo), at a fixed 2 credits. The cheapest real test of the whole "
             "loop: brief, plan, approval, generation, measurement, decision.",
    "depends_on": ["T0"],
    "needs": "a WAV of the track the sound is for (or of a reference in the wanted key and tempo)",
    "spend": "2 Suno credits, fixed (one sounds-create call, two takes)",
    "steps": [
        "run the studio-brief skill for a loop or one-shot 'for this track'; it ends in a create_sound plan",
        "Krish approves: account, 2 credits; account-usage before and after",
        "run the plan's sounds-create; download both takes (approve a download credit if asked)",
        "trackcard produce compare <track.wav> <take.wav> for each take (tempo and key relation)",
        "Krish says for each take whether he would use it; trackcard produce decide",
    ],
    "measures": [
        {"name": "credits_per_call", "how": "account-usage before minus after", "pass": "== 2"},
        {"name": "fits_track", "how": "takes whose key_relation is same or compatible and, for a loop, bpm_agree "
         "is true", "pass": ">= 1 of 2"},
        {"name": "krish_would_use", "how": "takes Krish says he would use", "pass": ">= 1 of 2"},
    ],
})

TRIALS.append({
    "id": "T11",
    "title": "A song grown from takes he kept",
    "claim": "Suno audio-create, given one or two takes he kept as references and a description in his own words, "
             "returns two song sketches that stay in the takes' key and tempo, for a cost that is then known.",
    "depends_on": ["T10"],
    "needs": "one or two takes he kept, still in his Suno library, and their WAVs for the comparison",
    "spend": "Suno credits: one audio-create call (2 songs; the price is unknown until this trial), with the most he "
             "accepts named at approval; plus 1 download credit per song to measure it",
    "steps": [
        "trackcard produce plan with intent_kind create_song and the kept takes as target_candidate_ids",
        "Krish approves: account, the most credits he accepts, knowing the price cannot be capped in advance",
        "account-usage (free) -> run the plan's audio-create exactly as prepared -> audio-wait -> account-usage",
        "download each song (a download credit each, approved); trackcard produce import",
        "trackcard produce compare <kept take.wav> <song.wav> for each song and each take",
        "Krish says of each song whether he would keep it; trackcard produce decide",
    ],
    "measures": [
        {"name": "credits_per_call", "how": "account-usage before minus after", "pass": "recorded"},
        {"name": "outputs_per_call", "how": "songs returned by the call", "pass": "== 2"},
        {"name": "holds_key_and_tempo", "how": "songs whose key_relation is same or compatible and whose bpm_agree "
         "is true against a kept take", "pass": ">= 1 of 2"},
        {"name": "take_survives", "how": "the best chroma_similarity of each song against the kept takes",
         "pass": "recorded"},
        {"name": "krish_would_keep", "how": "songs Krish says he would keep working on", "pass": ">= 1 of 2"},
    ],
})

BY_ID = {t["id"]: t for t in TRIALS}


def _ledger(repo: Path) -> list[dict]:
    p = repo / LEDGER
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def board(repo: Path) -> dict:
    """Every trial's latest verdict, and the next one to run: the first not passed whose dependencies have passed."""
    latest: dict[str, dict] = {}
    for row in _ledger(repo):
        latest[row["trial"]] = row
    rows, ready = [], []
    for t in TRIALS:
        last = latest.get(t["id"])
        status = last["verdict"] if last else "not_run"
        waiting = [d for d in t["depends_on"] if (latest.get(d) or {}).get("verdict") != "pass"]
        rows.append({"id": t["id"], "title": t["title"], "status": status, "last_run": (last or {}).get("date"),
                     "waiting_on": waiting, "spend": t["spend"]})
        if status != "pass" and not waiting:
            ready.append(t)
    return {"trials": rows, "passed": sum(r["status"] == "pass" for r in rows), "total": len(TRIALS),
            "next": ready[0] if ready else None, "also_ready": [t["id"] for t in ready[1:]],
            "plan_doc": "docs/producer/BATTLE_TEST.md", "ledger": str(LEDGER)}


def guide(repo: Path) -> dict:
    """The short form a tool returns with every context read, so each session knows where the battle test stands."""
    b = board(repo)
    n = b["next"]
    return {"passed": f"{b['passed']} of {b['total']}", "plan_doc": b["plan_doc"], "also_ready": b["also_ready"],
            "next": None if n is None else {"id": n["id"], "title": n["title"], "claim": n["claim"],
                                            "spend": n["spend"], "needs": n.get("needs"), "when": n.get("when"),
                                            "measures": [f"{m['name']}: {m['pass']}" for m in n["measures"]]},
            "rule": "A trial that spends anything runs only after Krish's exact yes for that run (account, source "
                    "sha256, maximum credits). Record every run with `trackcard produce record`."}


def record(repo: Path, trial: str, verdict: str, measures: dict[str, str], note: str, by: str,
           spent: str = "", today: str | None = None) -> dict:
    from ..engine import privacy

    t = BY_ID.get(trial)
    if t is None:
        raise ProducerError("trial_unknown")
    if verdict not in VERDICTS:
        raise ProducerError("verdict_invalid")
    known = {m["name"] for m in t["measures"]}
    if not measures or set(measures) - known:
        raise ProducerError("measure_unknown")
    if by not in ("krish", "calvin", "claude"):
        raise ProducerError("actor_unknown")
    row = {"trial": trial, "date": today or date.today().isoformat(), "verdict": verdict, "measures": measures,
           "spent": spent, "note": note, "by": by}
    if privacy.scan(json.dumps(row)):
        raise ProducerError("private_value_in_record")
    p = repo / LEDGER
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return row
