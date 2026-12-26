# The producer's battle test

Phase 1 of the producer (`src/trackcard/producer/`) was built from what the providers' tool schemas *say*. Nothing has
yet been run to see what the providers *do*. This page lists every claim the producer rests on, in the order each can be
proven, with the exact steps, what each run may spend, and the numbers that decide it. The definitions are code
(`src/trackcard/producer/trials.py`), and a test fails if this page and the code disagree.

## Every session, before production work

1. **See where it stands.** `trackcard produce trials` prints every trial's latest result, the next one to run and
   the others that are ready. The MCP tool `read_production_context` returns the same in its `battle_test` block, so a
   session using the tools sees it without reading this page.
2. **Say which trial the work advances.** If the work advances none, say so.
3. **Ask before anything that spends.** Ask in one line, naming the trial, the account, the source file's sha256 and
   the maximum credits or tokens, for example: *Run T2 on your Suno account, uploading idea.wav (sha256 3f2a...),
   spending at most 40 credits?* Free reads (Splice search, Suno `audio-analysis`, `audio-listen`, `account-usage`)
   need no yes.
4. **Measure with the tools below.** A trial passes only on its measured numbers, never on a description of the
   output.
5. **Record every run, including failures and inconclusive runs:**
   `trackcard produce record T2 --verdict pass --measure credits_per_call=... --measure outputs_per_call=2 --spent "N Suno credits" --by claude --note "..."`.
   The ledger (`docs/producer/trials.jsonl`) is public, so the command refuses email addresses, Drive and private
   SoundCloud links. Never put a provider clip id, an account balance or a Drive id in a note.
6. **Commit the ledger line** on the session's branch with the rest of the work.

## How to measure

| Tool | What it gives | Cost |
|---|---|---|
| `trackcard produce compare SOURCE CANDIDATE` | `chroma_similarity` (0 to 1: how closely the source's harmonic sequence appears anywhere in the candidate, at the best of 12 transpositions; `chroma_shift_semitones` says which), tempo and key of both with `bpm_agree` and `key_relation` (same, compatible, other) | free, local |
| `... --region START_S END_S` | `outside_change_db` and `inside_change_db`: the difference from the source, relative to the source's level, outside and inside the edited range, after aligning the files and matching level. A precise edit is at or below -30 dB outside and at or above -10 dB inside | free, local |
| `trackcard analyze FILE` | the full card: tempo, key, sections, loudness, drops | free, local (stems on the worker) |
| Suno `account-usage` | credits before and after a call: the only cost receipt | free |
| Suno `audio-analysis`, `audio-listen` | Suno's own read of a clip, before any download | free |
| Krish's ear | the decisive measure for taste, recognisability and seams; asked blind where the trial says so | his time |

`chroma_similarity` is a proxy for "recognisable". When it and Krish's ear disagree, his ear decides, and the
disagreement is recorded (T4 measures exactly that).

## What a result changes

| Result | What it means for the producer |
|---|---|
| T1 `fit_rate` below 0.6 | The brief's Splice arguments need work (`engine/brief.py` `splice_args`). That is an engine change, not a producer one. |
| T2 `retry_charged` above 0 | Suno's idempotency is not to be trusted. No automatic retry, ever; phase 3's broker must reconcile by reading the library before any resubmit. |
| T2 `credits_per_call` recorded | Song generation gets a fixed cost in `capabilities.py` and can reach a verified cost bound. |
| T3 fails | Suno's analysis cannot screen candidates; measure only after download, with trackcard. |
| T4 `influence_orders_similarity` false, or the ear disagrees | "Keep the piano recognisable" has no reliable control. The producer must say so before each covers call. |
| T5 fails with T2 to T4 passing | The integration works and the musical hypothesis does not, yet. Record both; the next work is in how intent becomes words. |
| T6 passes | Suno's section edit is precise enough; the Soundverse lane stays parked. |
| T6 fails | Ask Krish whether to open the Soundverse lane (T7). Do not open it unasked. |
| T7 passes | The Soundverse lane comes out of `deferred_edit_lane` for section edits, by a change Krish merges. |
| T10 passes | The studio brief makes requests that fit his track; sounds become the cheap way to try an idea before a song. |
| T10 `fits_track` fails | The brief's tempo and key are not reaching the request, or Suno ignores them: check the plan's args before blaming the provider. |
| T11 `credits_per_call` recorded | A song made from references gets a known price in `capabilities.py`, the first real number for a song. |
| T11 `holds_key_and_tempo` fails | Growing a song from a kept take does not keep it usable beside that take. Say so before each such call, and try a cover of the take with a high `audio_influence` instead. |

## The trials

### T0. Offline guards hold

**Claim.** Nothing can dispatch without a grant, taste stays attributable, private values stay private.

**Depends on:** nothing  
**Spends:** none

Steps:

1. pytest -m "not slow" -q
2. trackcard brain check
3. trackcard brain check --taste taste/calvin

| Measure | How | Passes when |
|---|---|---|
| `tests_failed` | pytest summary | 0 |
| `brain_checks_ok` | both brain checks print ok | true |

### T1. Splice search fits the brief's measured gaps

**Claim.** The describe_a_sound arguments the brief writes for each gap return sounds in the track's key and tempo, so Splice search can run on any brief without a person shaping the query.

**Depends on:** T0  
**Spends:** none (search only; no download)  
**Needs:** one real brief (engine/productions/<slug>/brief.json) with at least one measured gap

Steps:

1. trackcard produce plan with intent_kind find_layer, one per gap (gap_index 0, 1, ...)
2. run each plan's describe_a_sound exactly as prepared (read_free: no grant needed)
3. for the top 5 results per gap, note key and bpm; Krish says whether any one is a sound he would use

| Measure | How | Passes when |
|---|---|---|
| `fit_rate` | share of top-5 results whose key is the brief's Camelot, a neighbour or the relative (or keyless), and whose bpm is within 3 of the brief's (or half/double, or a one-shot) | >= 0.6 |
| `gaps_with_a_pick` | gaps where Krish named at least one sound he would use | >= 1 |

### T2. Suno pilot: cost, two outputs, idempotent retry

**Claim.** One audio-covers-create call on an uploaded idea returns 2 candidates for a knowable credit cost, and repeating it with the same idempotency_key returns the same clips without a second charge.

**Depends on:** T0  
**Spends:** Suno credits: one covers call (unknown until this trial), capped by Krish at approval time; the cap covers a second charge in case the retry is not idempotent  
**Needs:** an owned 20 to 60 s idea (WAV) that Krish agrees to upload

Steps:

1. trackcard produce plan <intent> --source <idea.wav> (develop_idea_audio, 1 treatment, audio_influence 0.7)
2. Krish approves: account, the idea's sha256, maximum credits
3. account-usage (free) -> run the plan's upload-create, upload-complete and covers-create as prepared
4. audio-wait until both clips are ready; account-usage again
5. repeat covers-create with the identical arguments and key; account-usage again
6. trackcard produce import each candidate (op of the covers call) with --source suno

| Measure | How | Passes when |
|---|---|---|
| `credits_per_call` | account-usage before minus after the first covers call | recorded and <= the approved cap |
| `outputs_per_call` | clips returned by the first call | == 2 |
| `retry_charged` | credits spent by the identical repeat | == 0 |
| `retry_same_clips` | the repeat returns the first call's clip ids | true |
| `seconds_to_ready` | from covers-create to audio-wait done | recorded |

### T3. Suno's free analysis agrees with trackcard

**Claim.** Suno audio-analysis (free) reads tempo and key closely enough to screen candidates before anything is downloaded.

**Depends on:** T2  
**Spends:** up to 1 Suno download credit per candidate, only if audio-download says requires_credit

Steps:

1. audio-analysis on both T2 clips (free)
2. audio-download each as WAV (approve the credit if asked); trackcard analyze each

| Measure | How | Passes when |
|---|---|---|
| `bpm_agree` | candidates whose two bpm readings are within 1 (or half/double) | 2 of 2 |
| `key_agree` | candidates whose two keys are the same, a Camelot neighbour or the relative | 2 of 2 |

### T4. audio_influence keeps the idea recognisable

**Claim.** A higher audio_influence keeps more of the source (the piano motif) than a lower one, so 'keep the piano recognisable' has a real control.

**Depends on:** T2, T3  
**Spends:** Suno credits: two covers calls (price known from T2), capped at approval

Steps:

1. one plan with two treatments on the same idea: audio_influence 0.3 and 0.8, same style words
2. run both covers calls; import the 4 candidates
3. trackcard produce compare <idea.wav> <candidate.wav> for each
4. Krish listens to the 4 in shuffled order, blind to the setting, and says recognisable yes/no for each

| Measure | How | Passes when |
|---|---|---|
| `similarity_high` | mean chroma_similarity of the two 0.8 candidates | recorded |
| `similarity_low` | mean chroma_similarity of the two 0.3 candidates | recorded |
| `influence_orders_similarity` | similarity_high > similarity_low | true |
| `ear_recognisable_high` | 0.8 candidates Krish called recognisable | 2 of 2 |
| `ear_agrees_with_measure` | Krish's yes/no ordering matches the similarity ordering | true |

### T5. Words to a keeper

**Claim.** From Krish's own words and his accepted rules, the loop (plan, candidates, keep/reject/refine) reaches a candidate he keeps within a few rounds.

**Depends on:** T4  
**Spends:** Suno credits: at most 3 covers calls, capped at approval

Steps:

1. Krish says what he wants in his words; the plan keeps them whole and lists his accepted rules
2. each round: one call (2 candidates), Krish decides each with trackcard produce decide
3. refine carries his 'why' into the next round's words; stop at the first keep or after 3 rounds

| Measure | How | Passes when |
|---|---|---|
| `rounds_to_keep` | rounds until the first keep decision (4 if none) | <= 3 |
| `keep_rate` | keeps / candidates decided | >= 0.17 (1 in 6) |

### T6. How precise is a Suno section edit?

**Claim.** A Suno edit by description (reference_audio_ids plus words) changes only the named bars. Phase 1 labels it natural_language_only; this measures it.

**Depends on:** T5  
**Spends:** Suno credits: one audio-create call, capped at approval

Steps:

1. plan edit_section on the kept candidate for an 8-bar range; run it; import the result
2. trackcard produce compare <kept.wav> <edited.wav> --region <start_s> <end_s> (the plan's range)

| Measure | How | Passes when |
|---|---|---|
| `outside_change_db` | compare's outside_change_db | <= -30 (precise) |
| `inside_change_db` | compare's inside_change_db | >= -10 (it changed) |

### T7. Soundverse inpaint is precise where Suno is not

**Claim.** v5_inpaint with instrumental true regenerates only the given seconds and leaves the rest of the track sample-close, which is why Soundverse is the precise-edit lane.

**Depends on:** T6  
**Spends:** Soundverse tokens: one inpaint, capped at approval  
**When:** only if T6 fails its outside_change_db threshold and Krish asks for the Soundverse lane

Steps:

1. the same 8-bar range on the same kept candidate (under 60 s), instrumental true, a style prompt
2. trackcard produce compare <kept.wav> <inpainted.wav> --region <start_s> <end_s>
3. Krish listens across both boundaries for clicks or seams

| Measure | How | Passes when |
|---|---|---|
| `outside_change_db` | compare's outside_change_db | <= -30 |
| `inside_change_db` | compare's inside_change_db | >= -10 |
| `seams_heard` | boundaries where Krish hears a seam | 0 |

### T8. A Splice layer closes a gap in the next bounce

**Claim.** A sound picked in T1, put in the track, shows up as that gap closed in the engine's next brief.

**Depends on:** T1  
**Spends:** 1 Splice credit per sound downloaded, each approved

Steps:

1. download_asset the picked sound (approve the credit); Krish puts it in the track and bounces
2. the engine measures the new version; read its brief's changes.gaps

| Measure | How | Passes when |
|---|---|---|
| `gap_closed` | the picked gap is in the new brief's closed gaps | true |

### T9. Finish one

**Claim.** The producer gets one idea to a version Krish calls finished, with its lineage intact.

**Depends on:** T5  
**Spends:** as approved for the finishing steps (extension, stems, download)

Steps:

1. from a kept candidate: extend or join as needed (each call approved), download the WAV
2. trackcard produce import the final; trackcard produce decide keep with why 'finished'
3. trackcard analyze the final for loudness

| Measure | How | Passes when |
|---|---|---|
| `krish_calls_it_finished` | his words | true |
| `lineage_to_source` | the final's candidate record leads back to the source idea's sha256 | true |
| `integrated_lufs` | trackcard loudness | recorded |

### T10. A sound from a studio brief fits the track

**Claim.** The studio-brief skill turns a few words into a Suno sounds-create request whose two takes sit in the track's key (and, for a loop, its tempo), at a fixed 2 credits. The cheapest real test of the whole loop: brief, plan, approval, generation, measurement, decision.

**Depends on:** T0  
**Spends:** 2 Suno credits, fixed (one sounds-create call, two takes)  
**Needs:** a WAV of the track the sound is for (or of a reference in the wanted key and tempo)

Steps:

1. run the studio-brief skill for a loop or one-shot 'for this track'; it ends in a create_sound plan
2. Krish approves: account, 2 credits; account-usage before and after
3. run the plan's sounds-create; download both takes (approve a download credit if asked)
4. trackcard produce compare <track.wav> <take.wav> for each take (tempo and key relation)
5. Krish says for each take whether he would use it; trackcard produce decide

| Measure | How | Passes when |
|---|---|---|
| `credits_per_call` | account-usage before minus after | == 2 |
| `fits_track` | takes whose key_relation is same or compatible and, for a loop, bpm_agree is true | >= 1 of 2 |
| `krish_would_use` | takes Krish says he would use | >= 1 of 2 |

### T11. A song grown from takes he kept

**Claim.** Suno audio-create, given one or two takes he kept as references and a description in his own words, returns two song sketches that stay in the takes' key and tempo, for a cost that is then known.

**Depends on:** T10  
**Spends:** Suno credits: one audio-create call (2 songs; the price is unknown until this trial), with the most he accepts named at approval; plus 1 download credit per song to measure it  
**Needs:** one or two takes he kept, still in his Suno library, and their WAVs for the comparison

Steps:

1. trackcard produce plan with intent_kind create_song and the kept takes as target_candidate_ids
2. Krish approves: account, the most credits he accepts, knowing the price cannot be capped in advance
3. account-usage (free) -> run the plan's audio-create exactly as prepared -> audio-wait -> account-usage
4. download each song (a download credit each, approved); trackcard produce import
5. trackcard produce compare <kept take.wav> <song.wav> for each song and each take
6. Krish says of each song whether he would keep it; trackcard produce decide

| Measure | How | Passes when |
|---|---|---|
| `credits_per_call` | account-usage before minus after | recorded |
| `outputs_per_call` | songs returned by the call | == 2 |
| `holds_key_and_tempo` | songs whose key_relation is same or compatible and whose bpm_agree is true against a kept take | >= 1 of 2 |
| `take_survives` | the best chroma_similarity of each song against the kept takes | recorded |
| `krish_would_keep` | songs Krish says he would keep working on | >= 1 of 2 |

