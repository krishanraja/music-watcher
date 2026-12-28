# Quality manual

**What this repository makes.** Measured cards for the music Krish and Calvin make, a separate record of what each of them likes, and prepared requests for Suno and Splice. A brief for every new bounce is built and not switched on yet.

**What 11 out of 10 means.** Twenty real bounces are frozen on the worker, and the maker writes down tempo, key and main drop before seeing the card. The card gets tempo right on 19, the key right on 16 with its first answer, and the main drop within one bar on 18. Then the maker goes through the gaps it lists and says "yes, missing" to at least 7 in 10. All of these numbers are proposals; Krish has set none of them.

**Where it stands, 26 December 2026.** Krish's own answers cover three bounces, two of them versions of one track ([ear-checks.json](../taste/ear-checks.json)). The first answer for the key was wrong both times it was checked. No brief has been published, so the [North Star](NORTH_STAR.md) (90% within a day, by 22 February 2027) has no reading. Two of twelve trials for Suno and Splice have passed: the producer has made two loops, four takes in all, and the maker would use three of them.

## How to use this

1. Pick one part and read its entry.
2. Follow [The loop](#the-loop). Change one thing.
3. Prove it with the named check, then on a real bounce where the entry says the check cannot tell.
4. Write the reading back into **Last result** with its date and where it came from. If something got through, add a row to the misses table.

Every test named under "Blocks the merge" runs on each pull request in `.github/workflows/checks.yml`. All of it is made-up sound: no audio is ever committed here.

## The parts

### Tempo and key

- **Bar.** Tempo within 0.1 BPM of the maker's project, which is what the ear check asks (`tests/ear.py`). The key right with the first answer. The card's "also likely" key helps a person choose; it does not count as right.
- **Good.** 6 November: a bounce at 125 BPM had read 124.4, and read 125.0 after the whole file was searched for one steady grid (commit ff49fa2).
- **Bad.** 6 November: a track in D minor read as G minor on one bounce, and as D major with G minor second on a later one ([README](../README.md#limits-read-these)). Neither first answer was right. 25 December: on 309 electronic tracks with known keys, the method of that day put the right key first on 46.3%.
- **Check.** Blocks the merge: `pytest -m "not slow" -q` runs `tests/test_core.py` (six tempos, four keys) and `tests/test_whole_card.py` (one made-up bounce through the whole of trackcard except the stem separation, first answer only). It also runs `tests/test_key_benchmark.py`: the lean to minor may order keys but never invent a tie, every key is found from its own profile, and [KEY_BENCHMARK.md](KEY_BENCHMARK.md) may quote only the recorded numbers. Run by hand: `pytest -m slow tests/test_e2e_fixture.py` marks a real bounce against `taste/ear-checks.json`. That one passes on the second key and prints a warning when it does. Run by hand: `python tools/key_benchmark.py run` scores the key on 604 electronic tracks with known keys; it needs 850 MB of audio that is never committed. The made-up chords are plain; they are far easier than a riff that leans on the fourth and fifth.
- **Judge.** The maker, who knows the tempo and key of his own project. He writes them down before he sees the card.
- **Last result.** 6 November: tempo right on the one bounce where the reading was written down. First key right on none of two; second key right on one. No later mark on a real bounce is recorded. 25 December, after the key method was replaced (trackcard 0.5.0): first key right on 59.2% of 309 held-out electronic tracks with known keys, against 46.3% before; "confidence high" right on 73%. These are Beatport previews, not the makers' bounces.
- **Raise it.** Ask both makers for tempo and key on their last ten bounces; they can read them off the project. Add them to `taste/ear-checks.json`, put the WAVs in `tests/fixtures/` on the worker under the same names, and run the slow test there. Then measure the new key method on them before changing it again. To raise the benchmark itself, work on the dev half with `tools/key_benchmark.py`: one answer in nine is a fifth away and major tracks are found a third of the time, so those are where the gain is.
- **Stop when.** First answers are right on 8 in 10. Below that, stop tuning and ask the maker: `--key` settles it in one word.

### Drops and sections

- **Bar.** The main drop, each earlier drop and the cut before it within one bar of what the maker hears. Where a build starts, within four, because that is fuzzy by ear too. Both limits are in `tests/ear.py`. Section boundaries have no mark.
- **Good.** 6 November: the low end lands at 3:04 and the hats at 3:20, and the card said both, as the maker had (commit be74d0e).
- **Bad.** 6 November: the rule chose the drop that most layers join, and picked 2:30. The maker hears the main drop at 4:00 (commit 1ca7af1).
- **Check.** Blocks the merge: `pytest -m "not slow" -q` runs `tests/test_events.py` on hand-written levels, `tests/test_sections.py`, and `tests/test_whole_card.py`, where the earlier drop is the louder one and must not win. Run by hand: `pytest -m slow tests/test_e2e_fixture.py`. The pull request checks give the drop finder clean parts. They cannot see what happens when the separation smears a bassline into the drums.
- **Judge.** The maker, with the times written down before he reads the card.
- **Last result.** 6 November: the main drop matched on two tracks, after the rules had been changed to suit those same two tracks (commits be74d0e and 1ca7af1). No fresh bounce has tested them.
- **Raise it.** Take one bounce that has never been used here. The maker writes the drop, cut and build times first. Run the slow test once and record what it gets wrong, before changing any rule.
- **Stop when.** Five fresh bounces in a row have the main drop within one bar.

### Gaps and the sounds to look for

- **Bar.** A maker reading the list says "yes, missing" to at least 7 in 10 (a proposal). Each gap names its bars, the measurement behind it, and a tempo and key to search in. At most three a section.
- **Good.** The rule table in the [README](../README.md#whats-in-the-card): missing drums or bass count as a gap only in the loudest sections, because a quiet section is often meant to be quiet.
- **Bad.** 15 November: on a finished, released record the list read the arrangement's own choices as missing parts ([the note on that card](../taste/cards/README.md)).
- **Check.** Blocks the merge: `pytest -m "not slow" -q` runs `tests/test_brief_card.py`. It proves each of the nine rules fires on the numbers it names, and that the eight about a section stay silent on numbers just outside. It cannot tell a gap from a choice.
- **Judge.** The maker of that track, gap by gap: "missing" or "meant that".
- **Last result.** Never measured.
- **Raise it.** Print one real card, have the maker mark each gap, and count per rule (R1 to R9 in `src/trackcard/brief.py`). Drop or tighten the rule with the most "meant that". Then run trial T1, a free Splice search, once a real brief exists.
- **Stop when.** 7 in 10 hold on three tracks. More rules after that only make a longer list.

### The two records of taste

- **Bar.** A rule exists only when its own person accepted it, and each quote behind it is that person's words, letter for letter. At most three proposals a week for each person. These are Krish's ([DECISIONS.md](DECISIONS.md), 13 and 15 November).
- **Good.** 13 November: Krish accepted three rules, and each shows the words it came from ([APPROVED.md](../taste/APPROVED.md)).
- **Bad.** 14 November: 21 wrong recordings had been matched to 19 playlist tracks and would have been counted as his taste. Each match was checked again and all 19 were replaced ([GENERATION.md](../taste/graph/GENERATION.md)).
- **Check.** Blocks the merge: `trackcard brain check` and `trackcard brain check --taste taste/calvin` refuse a paraphrased quote. `pytest -m "not slow" -q` runs `tests/test_brain.py`, which fails if either approved list differs from what the accepted claims produce, so a rule typed in by hand is stopped. Nothing can tell whether the words were heard right, or whether the yes was given.
- **Judge.** Krish for his rules, Calvin for his. Nobody answers for the other.
- **Last result.** 25 December: both checks pass, on 12 rows of their words. Krish has three rules, all from 13 November, and three proposals made on 25 December waiting for him. Calvin has none; three proposals have waited since 15 November.
- **Raise it.** Krish answers the three proposals in [his list](../taste/APPROVED.md), in his words; then run `trackcard brain propose` again each week, since more patterns are marked "ready to propose" in [his table](../taste/brain/PATTERNS.md). Calvin answers his three before any more are made for him. A proposal about major or minor waits until the playlist is measured again with the key method of trackcard 0.5.0.
- **Stop when.** No pattern left meets the bar in `taste/brain/policy.json`. Then more words help; lower thresholds do not.

### Requests for Suno and Splice

- **Bar.** From a few words to a request the maker approves in at most six questions. Two takes come back and he would use at least one (trial T10). Nothing is spent, uploaded or downloaded without his yes for that run (Krish, 7 December, [DECISIONS.md](DECISIONS.md)).
- **Good.** 26 December: the first real request, a growling bass loop at 120 BPM in G minor, came back as two takes in that key, and the maker would use both. The first worked example in [examples.md](../.claude/skills/studio-brief/references/examples.md) shows the shape for a loop that fits a track: two questions, the phrase kept whole, the tempo taken from the track, and the key asked for because the card was unsure.
- **Bad.** 26 December: of two takes of a vocal loop asked for in D minor with no bass, one came back in G minor, with no voice by Suno's own tagger and 31% of its energy below 150 Hz. Neither take was a whole number of bars long (8.3 bars at 125 BPM). One call gives two different takes, and only one may match the request.
- **Check.** Blocks the merge: `pytest -m "not slow" -q` runs `tests/test_studio_brief.py`, `tests/test_producer.py` and `tests/test_producer_trials.py`. They plan every worked example, refuse what the providers would refuse, keep one person's rules out of the other's request, and block anything that costs money. They follow the providers' tools as read on 7 December, and cannot hear a result.
- **Judge.** The maker's ear, on each take. `trackcard produce compare` gives the numbers beside it.
- **Last result.** 26 December: T10 passed twice. First, a "surprise me" bass loop asked for at 120 BPM in G minor: both takes came back in G minor and the maker would use both. Then a chopped vocal loop for his track Closure, asked at 125 BPM in D minor: one take came back in D minor at 125 BPM with a voice, and he would use that one; the other came back in G minor with no voice by Suno's own tagger. Each run cost 2 credits as recorded, plus one download credit for each take. Both were measured against a made-up reference in the asked tempo and key, not against his track's audio. T11 then ran once: a track asked for from both bass loops he kept came back as two sketches in the loops' key and tempo, for 10 credits, the first receipt for a song; it waits for his ear. T1 to T9 have not run ([trials.jsonl](producer/trials.jsonl)).
- **Raise it.** Get his verdict on the two sketches of 26 December and record it. If he keeps one, refine it in his words for at most three rounds (T5's shape). For sounds, compare a take against the track's own audio once a WAV is at hand, and check each take for whole bars before sending it to him. T2 still tests an upload of his own idea, which nothing has tried.
- **Stop when.** T10 fails `fits_track` twice. Then the fault is in the request, so fix that before spending again.

### New releases

- **Bar.** Every artist is the act that made the playlist track, not a namesake. Nothing listed is older than the window or not out yet. A person scanning the list says "yes, worth a listen" to at least 3 in 10 (a proposal; Krish has set none).
- **Good.** 25 December: Deezer spells one act two ways, and the match was still made through a track of theirs that is in the playlist. The first version had matched 9 of the top 25 artists by name alone; after the fix, 1.
- **Bad.** 25 December: Deezer files acts that share a name on one page, so a short name such as "Edd" can bring in a namesake's release. Nothing catches that yet.
- **Check.** Blocks the merge: `pytest -m "not slow" -q` runs `tests/test_watch_releases.py` against a scripted catalogue: a namesake with the same song title is refused, a guest is not watched, the window holds, and one artist failing does not lose the rest. It never calls Deezer, so it cannot tell when Deezer changes what it returns.
- **Judge.** Krish for his list, Calvin for his: is this the artist they mean, and is the release worth a listen.
- **Last result.** 25 December, run from a cloud session: Krish's list watched 265 artists, matched 262 (247 by a track, 15 by name alone), and found 149 releases in 45 days. Calvin's watched 30, matched all 30 by a track, and found 36. Nobody has judged either list.
- **Raise it.** Krish reads the top 20 of [his list](../watch/krish/RELEASES.md) and marks each "right artist" or "namesake", and "would listen" or not. Fix the wrong matches in `watch/krish/artists.json`. Then rank by how recently he added the artist, and measure each release's 30 second preview for tempo and key, labelled as a preview.
- **Stop when.** No namesake in 20, and 3 in 10 are worth a listen, two Fridays running.

## The loop

For Suno and Splice, follow [the battle test](producer/BATTLE_TEST.md): twelve trials with steps, costs and pass marks. For the cards and the taste records, use the same shape:

1. Write down the answer first: the maker's tempo, key and times, or his verdict on each gap.
2. Measure without changing anything. That number is the baseline.
3. Change one rule. Run `pytest -m "not slow"`, then the slow test on every marked bounce, on the worker. A 4 to 5 minute track takes 3 to 4.5 minutes on a computer with four cores.
4. Keep the change only if more answers are right and none that was right is now wrong.
5. Leave every wrong reading in the set, with the maker's answer.

## Focus on

- Switching the engine on. `engine/productions/` holds only `aliases.json`. Phase 0 of [the roadmap](ROADMAP.md) has the steps.
- Key. It is the one reading known to be wrong on real music, and the Splice searches use it.
- Fresh bounces. Tempo, key and drops were corrected by ear three times on 6 November (commits ff49fa2, be74d0e, 1ca7af1), each time on the same few files.
- T10, the cheapest trial that makes a sound.

## Avoid

- Counting the second key as right. The slow test still passes on it; read its warning.
- Choosing the main drop by loudness or by how many layers join. It chose wrongly (commit 1ca7af1).
- Mixing the two people's rules. They were kept apart from 15 November (commit b0f74c1).
- Calling a trial passed without its numbers ([AGENTS.md](../AGENTS.md), "The producer").
- Letting a run overwrite the time a brief first went out. That lost the North Star's reading until 22 December (commit 692a23e).
- Putting a Drive id, a private link, an email address or audio in a commit. This repository is public, and an id is a working download link.

## Misses that became checks

| Date | What got through | What stops it now |
|---|---|---|
| 6 November | Tempo read 124.4 for a track at 125 | `tests/test_core.py`: within 0.05 BPM on a steady grid |
| 6 November | The wrong drop marked as main | `tests/test_events.py` and `tests/test_whole_card.py` |
| 7 and 11 December | A closeout note was refused only for having a title | `tests/test_closeout_fold.py`: a title and a reason after "holds." are both accepted |
| 11 to 21 December | A closeout note the fold could not place stopped every fold on main | `.github/workflows/closeout-check.yml` |
| 22 December | Each engine run overwrote when a brief first appeared | `tests/test_engine_run.py`: the first time is kept |
| 24 December | A pull request that changed only `docs/producer/` or `.claude/skills/` skipped the tests that read them | `.github/workflows/checks.yml` has no path filter |
| 24 December | A drop or tempo could be right in its own part and wrong on the card | `tests/test_whole_card.py` |
| 24 December | A rule typed by hand into an approved list passed every check | `tests/test_brain.py` |
| 24 December | Two gap rules, sub bass and sparse drums, could be deleted with every test still passing | `tests/test_brief_card.py`: one case for each rule |
| open (25 December) | A 20 second bass loop with no drums, made at 120 BPM, read as 162 | no check yet; Suno's own analysis read 120.1. Try the fixed-grid search on a file this short, and a test with a drumless loop |
| open | A wrong key on a real track | no check yet; it needs the makers' answers and the audio on the worker |
| open | A gap that the maker meant | no check yet |

## Open

- **The production engine.** Built and tested (`tests/test_engine_run.py`), with no run published. Its brief has the first claim on an entry above as soon as one exists. Krish starts a session on the worker and runs `trackcard engine setup`; `trackcard engine doctor` names anything in the way (`engine/README.md`, "Worker setup").
- **The twenty marked bounces.** They need the makers' answers, and a copy of the audio on the worker. A session does the rest.
- **T10 and T2.** Krish's yes for each run. T2 also needs an idea of his own to upload.
- **Taste proposals.** Calvin has three to accept or reject; the commands are in [his README](../taste/calvin/README.md). Krish's next three come from a session running the weekly command.
- **What the worker is running today.** Read live on the worker. The old Music Inspo watcher is not listed above because the engine replaces it.
