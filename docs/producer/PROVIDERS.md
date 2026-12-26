# Producer providers: what each tool may do

Read on 2026-12-07 from the live tool schemas of the three connectors in a Claude session. No tool here has been run
for its creative result (`behavior_tested: false` for every provider). This page is the human copy of
`src/trackcard/producer/capabilities.py`; the code is what the planner obeys, and `tests/test_producer.py` checks that
every tool the code lists appears here.

## Order

1. **Suno leads generation.** Develop an audio or MIDI idea, reinterpret it (`audio-covers-create` with
   `controls.audio_influence`), and measure the result for free (`audio-analysis`, `audio-listen`).
2. **Splice leads layers.** The brief's measured gaps already carry `describe_a_sound` arguments
   (`engine/brief.py` `splice_args`). Search, similar and compatible are free reads; a download spends a credit.
3. **Soundverse is a deferred precise-edit lane.** It is the only one of the three with an explicit time range on an
   instrumental edit (`v5_inpaint`, about a minute or less), a single fitted new part (`v5_stem_generate`), beat-snapped
   cuts and repeats, and a free MIDI/arrangement timeline with undo (`studio_edit`). The planner names it as an
   alternative and blocks it (`provider_trial_deferred`) until Krish asks for that lane. It is not used for generation.
4. **Ableton** stays behind Soundverse: only for an edit none of the above can make.

## Evidence levels

| Provider | documented | connected | schema_verified | behavior_tested |
|---|---|---|---|---|
| Suno | yes | yes | yes | no |
| Splice | yes | yes | yes | no |
| Soundverse | yes | yes | yes | no |

`connected` and `schema_verified` were observed in a session with the connectors live, through free reads only. Account
values (plan, balances) are never written in this public repository.

## What the planner refuses outright

A refusal is final; it is not a missing approval.

- A tool on a provider's deny list (`op_denied`) or not in the catalogue at all (`op_not_allowlisted`).
- `generate_public_url: true` on any call (`public_link_denied`). Public links are never prepared.
- `audio-download` with `confirm: true` (`download_confirm_not_preparable`): the first call is made without it, and the
  confirm only with that session's yes.
- `max_mode: true` unless explicitly requested (`max_mode_needs_explicit_request`).

## What blocks dispatch until a person decides

Every non-read operation needs a grant from a trusted issuer bound to the plan hash. In phase 1 there is no trusted
issuer, so nothing but a free read is ever dispatchable. Operations whose price is unknown carry `cost_unknown`, and a
plan with any of them has `cost_bound_verified: false`. An `approved: true` written into an intent is dropped and
recorded as `model_authored_approval`.

## Tools

### Suno (`first`)

| Tool | Side effect | Cost | Idempotency key | Needs | Notes |
|---|---|---|---|---|---|
| `account-usage` | read_free | none documented |  |  |  |
| `audio-costs` | read_free | none documented |  |  | the live credit price of stems, MIDI and a sound; read 2026-12-25: a sound 1, two-stem 10, twelve-stem 50, MIDI 10, matching the fixed costs recorded here; it gives no price for a song |
| `audio-retrieve` | read_free | none documented |  |  |  |
| `audio-wait` | read_free | none documented |  |  |  |
| `audio-analysis` | read_free | none documented |  |  | beats, bpm, meter, sections, key, mood terms; never charged |
| `audio-listen` | read_free | none documented |  |  | a text answer about the audio; never charged; 200 a day |
| `library-list` | read_free | none documented |  |  |  |
| `audio-upload-create` | upload_private_audio | none documented |  | audio.upload | uploads spend no credits; Suno's terms on uploaded inputs apply (architecture S10) |
| `audio-upload-complete` | account_write | none documented |  |  |  |
| `midi-upload-create` | upload_private_audio | unknown |  |  |  |
| `midi-upload-complete` | account_write | unknown |  |  |  |
| `audio-create` | spend | unknown (2 outputs a call) | required |  | 2 songs per call; reference_audio_ids edits by description only (no time-range parameter); midi_upload_id needs model v6-wild; one receipt, 2026-12-26: a call in simple mode with two references made 2 songs of about 100 s on v6.1 for 10 credits. One receipt is not a price list, so the cost stays unknown |
| `audio-covers-create` | spend | unknown (2 outputs a call) | required | controls.advanced (for controls.audio_influence) | controls.audio_influence 0-1: how close the cover stays to the source |
| `audio-extensions-create` | spend | unknown | required |  |  |
| `audio-full-song` | account_write | none documented | required |  | joining a chain is free |
| `audio-stems-create` | spend | fixed: two 10, twelve 50 (suno credits) | required | generate.stems |  |
| `audio-midi` | spend | fixed: 10 (suno credits) |  |  | documented as needing a Studio (Premier) plan |
| `sounds-create` | spend | fixed: 2 (suno credits) | required |  | two sounds per call, 1 credit each |
| `audio-download` | spend | fixed: 1 (suno download credits), the first answer says requires_credit |  |  | call without confirm first; confirm only with approval |

**Denied:** `account-upgrade`, `audio-edit`, `audio-like`, `audio-unlike`, `characters-save`, `image-create`, `playlists-add-clips`, `playlists-create`, `playlists-remove-clips`, `sequence-create`, `sequence-generate`, `speech-create`, `video-assemble`, `video-create`, `voices-start`, `workspaces-create`, `workspaces-update-clips`

### Splice (`first`)

| Tool | Side effect | Cost | Idempotency key | Needs | Notes |
|---|---|---|---|---|---|
| `describe_a_sound` | read_free | none documented |  |  |  |
| `find_similar_sounds` | read_free | none documented |  |  |  |
| `find_compatible_sounds` | read_free | none documented |  |  | results give the pitch shift to sit in key |
| `download_asset` | spend | fixed: 1 (splice credits), first download of an asset; repeats are free |  |  |  |
| `create_stack` | account_write | unknown |  |  | seed must be a loop; generate_public_url must stay false |
| `prompt_to_stack` | account_write | unknown |  |  |  |
| `update_stack` | account_write | unknown |  |  |  |

**Denied:** `share_stack`

### Soundverse (`deferred_edit_lane`)

| Tool | Side effect | Cost | Idempotency key | Needs | Notes |
|---|---|---|---|---|---|
| `v1_check_token_balance` | read_free | none documented |  |  |  |
| `v5_inpaint` | spend | unknown |  |  | one region by start/end seconds (about a minute or less); instrumental=true needs a style prompt, no lyrics; returns the full song with that region regenerated; Creator plan |
| `v5_stem_generate` | spend | unknown |  |  | one new part fitted to a source song, same length |
| `v5_remove_section` | spend | unknown |  |  | beat-snapped cut, no crossfade, tempo and pitch unchanged |
| `v5_repeat_bars` | spend | unknown |  |  |  |
| `studio_edit` | account_write | none documented |  |  | MIDI and arrangement timeline; every result carries an undo batch; free |

**Denied:** `computer-use_browse`, `dna-train-v1_train_artist_dna`, `file-manager_manage_file`, `pdl-cosmos-v1_distribution`, `rvc-train_train_voice`, `v5_draft_outreach`, `v5_playlist_pitch`, `vocal-clone-v9_vocal_clone`

