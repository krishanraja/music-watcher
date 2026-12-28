---
repo: krishanraja/music-watcher
product: music-watcher (trackcard and Krish's Music Brain)
as_of: 2026-12-28
head: 47a5d5d
lifecycle: building
production_url: none (runs on the worker server and on Krish's own machines)
state_doc: README.md
history_log: docs/history/LOG.md
truth_files: [docs/NORTH_STAR.md, taste/APPROVED.md]
authority_order: [docs/NORTH_STAR.md, AGENTS.md, README.md]
steward: https://github.com/krishanraja/ai-harness/blob/main/docs/steward/RUNBOOK.md
---

# music-watcher: where it is right now

## What it is

`trackcard` reads a WAV bounce locally and writes a plain-text card: tempo, key, a bar-numbered section map, which stems play in each section, the frequency balance, loudness, and a Splice brief of sounds that would fill measured gaps. `taste/` holds the Music Brain: what Krish likes, with its evidence. See `README.md`.

## Where it is right now (as of 2026-12-28)

<!-- north-star-state {"week_of":"2026-12-21","week_target":null,"current":null,"current_as_of":null,"current_source":null,"urgency":4,"urgency_reason":"not measured: the production engine has published no STATUS.md and no brief, so there is nothing to time"} --> **North Star number: U4, not measured.** Share of new bounces that get a production brief within a day of the drop: not measured, on the way to 90% by 22 February 2027, nine weeks away. The engine's first published run is what makes the first reading possible.

- The job that files session notes into this page now accepts a note with a title, and one that gives a reason after "holds." on its North Star line. On 7 and 11 December a note was refused only for its title, and the job then failed on every push to main until a later change put that right. The check that this job runs on each note is a byte for byte copy of `scripts/closeout/check.mjs` in ai-harness, the repository that holds the rules these projects share, as repaired on 28 December. A new test runs the job's own filing step on such notes. Nothing about how tracks are read, the records of taste or the engine changed. On the North Star: This repairs how notes are filed, and the number still has no reading. (2026-12-28)
- The producer made its first songs. Trial T11 ran once on Krish's yes: one track asked for from both bass loops he kept came back as two sketches, 109 and 98 seconds long, both in the loops' key and tempo (G minor, 120 and 121 BPM), for 10 Suno credits and one download credit each. That is the first receipt for what a song costs. The loops survive strongly in both sketches by the chroma measure. The run is recorded as inconclusive until Krish says whether he would keep either sketch. (2026-12-26)
- The producer can now plan a song grown from takes Krish already kept: a `create_song` request with the kept takes as references goes to Suno's audio-create in its simple mode, with the takes' Suno handles kept in private state and the style fields that mode refuses stopped before any call. Trial T11 measures it (twelve trials now). The first such plan is prepared and unspent: one instrumental track at 120 BPM in G minor that opens on the heavier bass loop and lifts into the uplifting one, in his own description of the two. What a song costs is still unknown, so the plan is blocked until he accepts a run whose price cannot be capped in advance. (2026-12-26)
- Trial T10 passed a second time, this time for one of Krish's tracks: a chopped vocal loop for Closure, asked at 125 BPM in D minor, for 2 Suno credits and one download credit for each take. He would use take B, the one that came back in D minor at 125 BPM with a voice in it. The other take came back in G minor, and Suno's own tagger hears no voice in it. The takes were checked against Closure's tempo and key from his ear check, not against Closure's audio. (2026-12-26)
- Trial T10 passed, the producer's first pass on real sound: Krish listened to both takes of the 25 December bass loop and would use both, one as "an uplifting progression" and one as "a heavier but really interesting setup". His words are in the evidence log, filed as new words because none of the fixed vocabulary matched them, and both keeps are recorded for that request only; no rule changed. Two of eleven trials have passed. That run was a "surprise me" against a made-up reference, so a loop for a track he names is still to run. (2026-12-26)
- The producer made its first sound. Trial T10 ran once on Krish's yes: a "surprise me" growling bass loop asked for at 120 BPM in G minor cost 2 Suno credits, as the catalogue said, plus one download credit for each of the two takes. Both takes came back in G minor, and Suno's own analysis read 120.1 and 121.6 BPM. trackcard read the drumless take as 162 BPM, which is a tempo miss now listed in the quality manual. The trial is recorded as inconclusive because Krish has not yet said whether he would use either take. (2026-12-25)
- Four things landed on 25 December and one thing still decides the North Star. Landed: the engine switches on with one command (`trackcard engine setup`, with `trackcard engine doctor`); the key reads right first on 59.2% of 309 held-out labelled tracks, from 46.3% (trackcard 0.5.0, `docs/KEY_BENCHMARK.md`); `watch/` lists new releases from each person's own playlist artists every Friday; and Krish has three taste proposals waiting in `taste/APPROVED.md`. Still undone: the engine has not published, so the number has no reading. (2026-12-25)
- Krish has three new taste proposals waiting, the first since 13 November: organic sounds and percussive bass (each said twice, across two tracks) and a loud low end (measured in 249 of 342 playlist tracks). Calvin's weekly proposals were not added to: three have waited for Calvin since 15 November, and one new candidate rested on the earlier key reading. Trial T10 is planned as a "surprise me" loop from Krish's taste (a growling bass loop at 120 BPM in G minor, 2 Suno credits fixed) and has not run. Suno's own price list, read on 25 December, matches the fixed costs in the catalogue. (2026-12-25)
- The key on a card is now measured against known answers, and reads better. On 309 held-out electronic tracks with expert key labels, trackcard 0.5.0 puts the right key first on 59.2% against 46.3% before, and "confidence high" is right on 73% against 57%. The method changed to a constant-Q pitch profile, a key profile made from electronic music and a small lean to minor; `docs/KEY_BENCHMARK.md` has the numbers and `tools/key_benchmark.py` reruns them. These are Beatport previews, not the makers' bounces, and cards measured before 0.5.0 keep their old key. (2026-12-25)
- The repository now watches for new music: `watch/krish/RELEASES.md` and `watch/calvin/RELEASES.md` list what the artists in each person's own playlist released in the last 45 days, with why each is there, from Deezer's public catalogue (no key). The first run watched 265 of Krish's artists (262 matched, 247 by one of their own playlist tracks) and found 149 releases; Calvin's 30 all matched and gave 36. A Friday job refreshes both and commits only under `watch/`; it has not run on GitHub yet. Gigs are not watched. (2026-12-25)
- Switching the production engine on is now one command on the worker, `trackcard engine setup`: it finds the Music Production and Inspiration folders in Drive by name, asks whose files are whose with emails masked, writes the private config, and on a yes installs the 15-minute timer and stops the Music Inspo watcher; `trackcard engine doctor` checks everything a run needs and names each fix. Neither prints a Drive id or an email. The engine itself has still not published. (2026-12-25)
- `docs/QUALITY_MANUAL.md` now says, for each part, what good means, the check, the last real result and what to try next. The first key a card gives was wrong on both bounces Krish checked, and no fresh bounce has tested the drops. (2026-12-24)
- The engine can now measure the North Star number. The registry keeps when each bounce's brief first went out, and `engine/STATUS.md` shows each week's share within a day of the upload. There is still no reading, because the engine has not published. (2026-12-22)
- **The engine that writes the briefs has not published yet.** `trackcard engine plan|run|resume` is built and tested (`engine/README.md`), but there is no `engine/STATUS.md`, no brief and no `engine/updates` pull request. (checked 2026-12-21)
- **trackcard works** as a command line and an MCP server (`README.md`): cards with sections, stems, drops, frequency balance, loudness and a Splice brief. It has been installed on the worker server since 14 November; its state there today is not verified, because a cloud session cannot reach the worker.
- **Two Music Brains, kept apart.** Krish's has 3 approved rules (`taste/APPROVED.md`). Calvin's has 3 proposals from 15 November waiting for Calvin and none approved (`taste/calvin/APPROVED.md`).
- **The producer plans and never spends.** `trackcard produce ...` turns a brief and one person's approved rules into a bounded plan of Suno, Splice or Soundverse operations and calls no provider. One of its 11 battle-test trials has run: T0 passed on 7 December (`docs/producer/trials.jsonl`).
- **The studio brief is ready to try.** The `studio-brief` skill (`.claude/skills/studio-brief/`) turns a spark into a planned Suno or Splice request: one open question, then one-tap choices from the person's own taste (`trackcard produce menu`, with `--find` for a playlist track's measured traits). The producer gains `create_song` (Suno audio-create, custom mode, two directions) and `create_sound` (Suno sounds-create, fixed 2 credits, tempo and key from the brief), with the providers' limits and mode conflicts refused before any call. Trial T10 (a sound from a brief fits the track) is ready. No provider called. (2026-12-11)
- **The Music Inspo watcher** has added one card, on 14 November (#3). It stops in the step that switches the engine on; its cards in `taste/inspo/` stay.

## What changed recently

- 2026-12-28 The job had refused two notes only for having a title, and it would also have refused a note that gives a reason, so it now runs the repaired check and a test holds it to both.
- 2026-12-26 A song's price was unknown and blocked every song plan; one receipt now exists (10 credits for a call that made two sketches from references), though one receipt is not a price list.
- 2026-12-26 The trial waited on the maker's ear; he gave it, so the verdict moved from inconclusive to pass.
- 2026-12-25 The producer had planned requests since 7 December and never sent one; it has now sent one and measured what came back.
- 2026-12-25 The key was the one reading known to be wrong on real music and had no measurement behind it, so it got a public benchmark with a held-out half, and the method that won on the other half.
- 2026-12-25 The repository was named a watcher and watched nothing; it now lists new releases from the playlists' own artists, matched by track so a namesake is not followed.
- 2026-12-25 The hand-written worker setup had kept the engine off since 16 November, so it became one guided command with a read-only doctor.
- 2026-12-24 Every pull request now runs the tests, whatever file it touches. One made-up bounce goes through the whole of trackcard except Demucs, and a rule typed by hand into an approved list is refused.
- 2026-12-22 The number was to be read from commit times, but every engine run replaces its one commit, so they were lost. Pull requests now refuse a closeout note the fold cannot place; such notes broke five folds on main in December. `AGENTS.md` names the North Star that was set on 29 November.
- 2026-12-21 Documentation checked against the code. The closeout fold had failed on every push to main since 11 December because the studio-brief note opened with a heading the fold cannot place; the note is now folded. The README names all five MCP tools, the roadmap no longer asks for a North Star that is set, and older entries moved to `docs/history/LOG.md`.
- 2026-12-11 The studio brief arrived (#26): Krish ruled that it lives here, "talk first, then taps", and that the first spend is a 2-credit sound.
- 2026-12-07 The producer arrived (#22): Suno and Splice lead, Soundverse only for precise edits (Ruling, Krish).
- 2026-11-29 The North Star was set (#20), and trackcard's MCP server gained two read-only tools (#18).

## What is next and what is waiting on Krish

- Next (2026-12-28): in a session Krish starts on the worker, run `trackcard engine setup` and say yes to the timer. Proof: the first `engine/updates` pull request, whose `engine/STATUS.md` gives the North Star its first reading.
- Waiting on Krish: a yes to trial T10, at most 2 Suno credits, for one loop or one-shot for a track they name. A session runs it through the `studio-brief` skill and records it with `trackcard produce record`.
- Waiting on Krish: T2 (`docs/producer/BATTLE_TEST.md`) needs an exact yes for one upload of an owned 20 to 60 second idea and one `audio-covers-create` call. T1, a free Splice search, clears itself once the engine writes its first real brief.
- Waiting on Calvin: accept or reject the three open proposals; the commands are in `taste/calvin/APPROVED.md`.
- Waiting on Krish: the repository secret `CLAUDE_CODE_OAUTH_TOKEN`. A session can then add the nightly docs steward (audit issue #30).
- Open: how the content engine calls `trackcard` for audio treatment. Nothing calls it yet; a content-engine session proposes the call.
- North Star check (2026-12-28): holds.

## Read next

- `docs/NORTH_STAR.md`: the number, what counts, and who changes it.
- `AGENTS.md`: the rules for sessions, provenance, privacy and spending.
- `README.md`: every part, how they fit, and the trackcard reference.
- `engine/README.md`: the production engine and its worker setup.
- `docs/producer/BATTLE_TEST.md`: what the producer has proven and what to run next.
- `docs/DECISIONS.md` and `docs/ROADMAP.md`: what was decided, and the proposed order of work.

## Do not trust

- `PLAN.md`: the original build plan for trackcard, kept as history.
