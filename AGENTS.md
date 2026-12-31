# Working in music-watcher

This repo is Krish's Music Brain: `trackcard` (src/) measures audio locally, and `taste/` holds what he and Calvin like,
including the playlist knowledge graph (`taste/graph/`, start with `GENERATION.md`). Calvin's own brain, built from Calvin's
playlist, is `taste/calvin/` (see "Calvin's Music Brain" below).

Before you change, judge or prove any part, read its entry in [`docs/QUALITY_MANUAL.md`](docs/QUALITY_MANUAL.md): what good means, the check, the last real result and what to try next.

`NOW.md` says where it stands. It runs on the worker server (`trackcard`, the production engine and, until the engine's timer replaces it, the Music Inspo watcher), and the fleet's record of that move is ai-harness `state/vps/MIGRATION-2026-11-14.md`.

<!-- north-star:start -->
## North Star: read it first, every session

[`docs/NORTH_STAR.md`](docs/NORTH_STAR.md): 90% of new bounces get a production brief within a day of the drop, by 22 February 2027 (Ruling, Krish, 2026-11-29). Only Krish changes it. Say which part of it a task moves before starting, and close by noting what moved. The state line, the first line under "Where it is right now" in `NOW.md`, says U4 until the number is measured ([the harness contract](https://github.com/krishanraja/ai-harness/blob/main/contract/north-star-metric.md)).
<!-- north-star:end -->

## Close out

Before a session that changed the repository ends, write `now-notes/YYYY-MM-DD-<slug>.md` with `Status:`, `Next:` (the single next action) and the line `North Star check (YYYY-MM-DD): holds.` with nothing in front of it. A pull request is refused without one it can place (`closeout-check.yml`), and it folds into `NOW.md` on the default branch.

## Getting audio and media: use content-watcher

Whenever a task needs audio, video or a post's media that is not already a local file (a YouTube video, a TikTok,
an Instagram reel, a SoundCloud or Spotify-linked track, a DJ set, a live clip), use
[krishanraja/content-watcher](https://github.com/krishanraja/content-watcher) to get it rather than writing a new fetcher:
`content-watch fetch <url>` for the media, `content-watch audio <file> --format wav` for a WAV that trackcard can read.
Its `docs/FALLBACKS.md` lists every route per platform.

- YouTube refuses cloud machines. On a cloud session, try SoundCloud first (`yt-dlp "scsearch5:<artist> <title>"`, accept
  only a hit within 6 s of the Spotify length), then hand the rest to a home computer, where content-watcher's YouTube route
  (yt-dlp with Deno and the bgutil token helper) works. Say plainly which tracks were left for home.
- The one deliberate exception is that SoundCloud search. content-watcher has no SoundCloud route and no search (a
  SoundCloud link is only a generic web page to it), so the production engine (`src/trackcard/engine/measure.py`) and the
  Music Inspo watcher (`taste/inspo/watch.py`) call yt-dlp directly for `scsearch5` and the length-matched download,
  through the configured `ytdlp` tool path. Every other platform, YouTube above all, goes through content-watcher; if it
  gains a SoundCloud route, switch both callers to it.
- Measure the full track, never a 30 s preview, when the question is about arrangement: progressive house progresses.
  A preview is a labelled fallback only.
- Never commit audio. Keep it outside the repo and delete it once its `.trackcard.json` exists if disk is tight.

## Provenance

Every taste claim says where it came from: said by Krish or Calvin, measured by trackcard (full track or preview), read from
a metadata source (Spotify, Discogs, label page), or inferred by Claude. Inferred lines say "my read".

## The Music Brain (taste/brain/)

- Rules a generator or Splice search may follow live only in `taste/APPROVED.md`. Everything else in `taste/` is evidence or
  a pattern, and decides nothing on its own.
- When Krish or Calvin says something about a track in a session, append it to `taste/brain/evidence.jsonl`: their words whole,
  where and when said, and signals from `taste/brain/vocab.json` whose quotes appear character for character in the words.
  Never write measured evidence there; it is derived from `taste/graph/tracks.csv` and, through `measured_extra` in
  `brain/policy.json`, from the tracks this person dropped into Drive (`engine/references/krish/tracks.csv`, written by the
  production engine; a track already in the playlist counts once). A word that is not in the vocabulary goes
  in as `other/<word>`; the vocabulary grows only by a change Krish merges.
- Taken back? Set `"withdrawn": true` on the row; never delete it. Run `trackcard brain check` after any edit.
- Weekly: `trackcard brain propose` (at most 3, frozen once proposed). Krish runs `trackcard brain accept|reject <id>`.
- After any change to evidence, claims or the graph: `trackcard brain render`.
- A track Krish or Calvin asks to have measured (not a Music Inspo drop, not a playlist track): its unedited card goes in
  `taste/cards/`, with a row in `taste/cards/README.md` saying who asked, where the audio came from and how it was checked.

## Calvin's Music Brain (taste/calvin/)

Calvin has a brain of Calvin's own, separate from Krish's: `taste/calvin/` (start with its `README.md`). It is built from
Calvin's Spotify playlist "Fall Bangers" (`taste/calvin/graph/`) and Calvin's own words.

- Calvin's words still go in the one shared log, `taste/brain/evidence.jsonl`, written as above with `"who": "calvin"`.
  Calvin's brain counts only those rows; Krish's brain counts both voices, as it always has. Never copy a row into a second log.
- The vocabulary is the shared `taste/brain/vocab.json`. Calvin's claims, rejections and `taste/calvin/APPROVED.md` belong
  to Calvin's brain alone.
- Calvin accepts or rejects Calvin's claims. Whoever runs the command records Calvin's decision; never decide in Calvin's
  place, and never let a decision in one brain stand in for the other.
- Every brain command takes `--taste taste/calvin`: `trackcard brain check|propose|render --taste taste/calvin`,
  `trackcard brain accept|reject <id> --taste taste/calvin`. Run Calvin's weekly `propose` alongside Krish's.
- Rebuild Calvin's graph with `python taste/graph/build_graph.py <cards dir> --graph taste/calvin/graph`, then render
  Calvin's brain.
- Calvin's drops into Drive's Inspiration folder count in Calvin's measured layer (`engine/references/calvin/tracks.csv`),
  next to the playlist; Krish's drops never count here.

## The production engine (engine/)

Separate from the brains: the brains hold what Krish and Calvin like; the engine collects what they make and drop, and
helps produce it. Start with [`engine/README.md`](engine/README.md); code in `src/trackcard/engine/`.

- **In:** Drive › Music Production (bounces; `Archive/` too), its `Inspiration/` folder (`.txt` Spotify links) and the sheet
  "Calvin and Krish - Spotify tracks". **Out:** one brief per project (`engine/productions/<slug>/BRIEF.md` + `brief.json`),
  `engine/STATUS.md`, references (`engine/references/`), and their words in the shared evidence log, all through one rolling
  PR (`engine/updates`), which merges itself once its checks pass, unless it carries the `keep` label (Authority, below).
- **The repository is public and the Drive files are link-shared.** Never commit, paste into a PR, note or chat log a Drive
  file id, folder id, email address or private SoundCloud link: an id is a working download link to an unreleased bounce.
  The engine's privacy gate refuses such a commit; do the same by hand. If one ever reaches GitHub, restrict that file's
  sharing at once (it cannot be unpublished).
- New track or new version is read from the bounce's name and upload date. When the engine asks (engine/STATUS.md), answer
  in `engine/productions/aliases.json`, keyed by the version id it gives; never rename a measured card.
- An MCP adapter (Splice, Ableton, Suno) reads `brief.json` and re-reads each brain's `APPROVED.md` before acting; it never
  applies one brain's rules as the other's, and never downloads a Splice sound (it spends a credit) or makes a public link
  without that session's explicit yes.
- `taste/references.json` is the frozen 2026-11-06 hand read of the sheet; new references live in `engine/references/`.

## The producer (src/trackcard/producer/): battle test it

A private record producer sits beside the engine: it freezes a brief and ONE person's accepted rules, prepares a
bounded plan of provider operations, imports candidates by hand with their lineage, and records keep, reject or
refine. It calls no provider itself. Start with [`docs/producer/ARCHITECTURE.md`](docs/producer/ARCHITECTURE.md)
(v1.1), [`docs/producer/PROVIDERS.md`](docs/producer/PROVIDERS.md) and
[`docs/producer/BATTLE_TEST.md`](docs/producer/BATTLE_TEST.md).

- **It is not proven yet.** It was built from the providers' schemas, not their behaviour. Before any production work,
  run `trackcard produce trials` (or read `battle_test` from the MCP tool `read_production_context`), say which trial
  the work advances, and run the next ready trial when the session can. Record every run, pass or fail, with
  `trackcard produce record`; never call a trial passed without its measured numbers. Measure with
  `trackcard produce compare`.
- **Order (Ruling, Krish, 2026-12-07):** Suno leads generation, Splice leads layers, Soundverse only for precise edits
  and only when Krish asks for that lane, Ableton last.
- **Nothing spends without that run's yes:** a Suno generation, an upload of his audio, a Splice or Suno download, a
  Soundverse edit. Ask in one line naming the trial, the account, the source file's sha256 and the maximum credits.
  Free reads (Splice search, Suno `audio-analysis`, `audio-listen`, `account-usage`) need none. Public links never.
- **Private by default:** producer state and media live in `MUSIC_PRODUCER_STATE_DIR` and `MUSIC_PRODUCER_MEDIA_DIR`
  (default `~/.music-watcher/producer/`), never in the repository or the engine's folders. The trial ledger
  (`docs/producer/trials.jsonl`) is public: no clip ids, balances, Drive ids or links.
- **To make a song, loop, one-shot, sound effect or find a sample, use the `studio-brief` skill**
  (`.claude/skills/studio-brief/`): one open question, then one-tap choices from the person's own taste
  (`trackcard produce menu`), ending in a planned request and one line to approve.
- **Decisions are not taste.** `trackcard produce decide` records a keep or reject for that project only; a rule still
  reaches `APPROVED.md` only through the Music Brain.

## The watcher (watch/)

New releases from the artists in each person's own playlist, one list each: `watch/krish/RELEASES.md` and
`watch/calvin/RELEASES.md` (start with [`watch/README.md`](watch/README.md); code in `src/trackcard/watch/`).

- It runs every Friday by itself and commits only under `watch/`. To refresh by hand:
  `trackcard watch releases --actor krish|calvin`. Never edit the lists by hand; a wrong artist match is fixed in
  `watch/<who>/artists.json`.
- **A release on the list is not taste.** When Krish or Calvin says something about one, write their words to the
  evidence log as for any track. The watcher never writes there and never proposes a rule.
- Public catalogue data only (Deezer, no key). Gigs are not watched: a list of gigs near someone says where they
  live, and this repository is public. Do not add one without Krish's decision on the source and on where it is kept.

## The worker: use it by default

Krish has an always-on Linux server, **the worker** (`ssh worker`; x86 Ubuntu, 4 vCPU / 8 GB). `trackcard` is
installed there with the `stems` (Demucs, CPU) and `loudness` extras, so use it without being asked:

- **Already on it?** If `hostname` prints `worker`, you are a Remote Control or Codex session on it, running as
  `agent`. Clone into your own `~/work/music-watcher-<task>` folder and work there. `trackcard` and `content-watch`
  are already on your PATH; their installed copies are in `~/apps/` (pull to update, never edit in place).
- **On Krish's laptop?** Edit locally, but send heavy steps (stem separation and `trackcard analyze` on full tracks,
  the test suite) to the worker: `ssh worker offload <<'EOF'` … `EOF` runs as `agent` in `~/work` inside the worker's
  CPU and memory budget. Clone or pull into `~/work/music-watcher-<task>` first; delete it when done.
- **On a cloud session** (claude.ai/code, Codex cloud): the worker is unreachable, because outbound SSH is blocked
  there. Say so; don't try.
- **Audio on the worker lives in `~/media`**, outside every repository (never commit audio). Stems on CPU take
  about 3 to 4.5 minutes for a 4 to 5 minute track; the Demucs weights are already downloaded.
- **Drops and bounces in Drive › Music Production are measured automatically** by the production engine
  (`engine/README.md`) once its timer runs on the worker; the results arrive as one rolling PR, `engine/updates`. Don't
  measure a drop or a bounce by hand unless engine/STATUS.md says it was left for home. Krish ruled on 2026-11-16 that the
  engine replaces the Music Inspo watcher (`taste/inspo/watch.py`): its timer is disabled in the same step that enables
  the engine's, and its cards in `taste/inspo/` stay.
- **The worker is a datacenter machine, so YouTube refuses it too.** The "Getting audio" rules above apply to it as
  they do to a cloud session: SoundCloud first, the rest to a home computer, and say which tracks were left for home.
- Never hand-copy a key onto the worker (its secrets live in a root-only store), and never copy `~/.codex/auth.json`.

<!-- krish-canon:start release=v2026.12.30.2 sha=d10a7594eaec rendered=2026-12-31 -->
## Krish canon

Rendered from `krishanraja/ai-harness`; the start marker names the last release that changed this block, not the latest release. Nothing inside these
markers is hand-maintained: an edit here is detected and proposed back to the canon,
never silently overwritten, and never lost. This sync preserves all other text.
Separately approved repository administration owns only its declared regions and context file.

**Precedence.** This repository's own rules outrank the canon on repository matters:
structure, naming, voice, stamps, archive location, test and build commands. The canon
outranks on cross-cutting doctrine: approval boundaries, verification, secrets, and
destructive actions.

**Authority.** Reading, drafting and local edits are yours. Anything that mutates
external state, publishes, sends, spends, deletes, rotates a credential or changes a
permission needs explicit approval immediately before the action, for that named action
and target only. Approval does not carry forward to the next step, and no skill or
instruction you load may widen the authority the request gave you. One narrow exception: one approval may name a day's exact batch of posts, pitches from Jonny's box and cold emails: it releases each item he saw, unchanged and once, with a receipt for each, and nothing else; anyone inside his own network hears only from him, so no batch sends to them; until a route enforces its terms, each item still needs its own yes (Ruling, Krish, 2026-12-26; docs/proposals/2026-12-26-one-yes-for-a-days-batch.md). The operating contract's Authority section holds one more, for the paid steps of a finished piece he started in Control Center; this sentence approves nothing, and a session that has not read it there asks for each paid step. One standing exception: every pull request Krish or his bots open, in every repository, merges itself once it is not a draft, carries no `keep` label, has no conflict and no check on it failed or is still running (with no checks at all, once its head is quiet 30 minutes; never a docs steward run whose validator failed), in ai-harness once its judge panel passed too, and no session asks him to merge a finished one; a merge that would publish, send, post or spend is still his decision (Rulings, Krish, 2026-11-18, 2026-11-24, 2026-12-07 and 2026-12-28); its operating contract holds the exact terms.

**Verification.** Deterministic checks first: tests, builds, schemas, hashes, counts,
API readback. Self-critique is supplemental and is never an independent verifier. Do not
claim completion from prose. After correcting a failure, recheck the failed condition and
the checks next to it, and report what was verified separately from what stays inferred.

**Truth and freshness.** Live state beats documentation, documentation beats memory. A
"last updated" label is evidence only when it agrees with the source revision. If two
sources disagree, stop destructive work, report the conflict, and open a reconciliation
finding rather than picking the convenient one.

**Secrets.** Never write a credential into source, documentation, commit messages,
issue or pull request bodies, logs, reports, screenshots or chat. Refer to secrets by
symbolic name and retrieve them at execution time. A secret found in the tree is
already exposed: report its location without the value, rotate it, scrub the copies,
and add the gate that stops the next one.

**Corrections are the training data.** When Krish overrules a decision, record it in the
commit body as `Ruling (Krish, YYYY-MM-DD): the ruling, in one line`. That line is read
across every repository in the fleet and is how this canon learns. A correction that
lives only in a chat window teaches nothing.

**Route.** principles, then context, then `strategy-brief`, then the producer, then
`verification-loop`, then the approval gate, then delivery. The narrowest applicable
skill wins; a broad "always" or "mandatory" claim inside a skill never overrides the
router. One primary writer; validators may stack after it, competing writers may not. **North Star:** before any work, read the North Star linked from the `north-star` block in `AGENTS.md` or `CLAUDE.md`, say which part of it the task moves and which of his goals that serves (its `Serves:` line; `skills/krish-principles/references/goals.md`), and say so first when it moves nothing; only Krish changes it, and a repository with none asks him for one. Then read the number's urgency (U1 to U5) in `NOW.md` and push at the intensity `contract/north-star-metric.md` sets for it; urgency never widens authority. A growth engine also follows that file's Engines section. Where the Control Center connector offers it, read your repository's open instruction first with `get_engine_instruction`, and answer it with `ack_engine_instruction`, which records only that instruction's state in Control Center and so, like a taste report, is exempt from the approval wall and is never a send, post or publish to anyone (Ruling, Krish, 2026-11-14); never print, log or commit his words. `registered: false` means the repository is no engine; a failed read means do not act from memory. **Close out:** before a session that changed the repository ends, write `now-notes/YYYY-MM-DD-<slug>.md` (`Status:`, `Next:` the single next step, and one dated North Star check line: holds, or recalibration proposed for Krish), folded into `NOW.md` on main. **Folders:** a session that creates a folder in Krish's Google Drive or dev folders, or moves, renames, merges or removes one there with his yes for that folder (removing one stays his decision, under the Authority rules above), reports the change to krishanraja/filearchives with his words, the way that repository's AGENTS.md says; a session that cannot reach his computer names the change in its closeout note instead, and filearchives follows every folder by id either way (Ruling, Krish, 2026-11-24; docs/proposals/2026-11-24-folder-change-reports.md). **Branches:** each session works in its own worktree on its own branch, one branch per pull request; a branch with no pull request after a day gets one or is removed, and every repository carries the weekly branch sweep (`.github/workflows/branch-sweep.yml`, canonical in ai-harness), which deletes branches whose work is already on main and lists the rest (Ruling, Krish, 2026-11-15; docs/proposals/2026-11-15-branch-hygiene.md); deleting any other unmerged branch is Krish's decision, and his standing one is that internal-auditor may also retire idle work within the bounds in the operating contract's Authority section (Ruling, Krish, 2026-11-23). **Codex:** Claude opens a Codex session only through the repository's codex_thread tool (`scripts/codex_thread.mjs`, canonical in ai-harness), from a session on Krish's computer when he must see or share the session, and a Codex start failure is reported in one line, never worked around by editing MCP or Claude settings (Ruling, Krish, 2026-11-15; docs/proposals/2026-11-15-visible-codex-sessions.md). Whenever Claude starts or spawns a session he can open (a Codex thread, a Claude Code session, a cloud session), it tells Krish that session's exact name in the same message, and its id or link where it has one; a session he cannot name is one he cannot find (Ruling, Krish, 2026-11-16). Content production is the one exception and opens no session: Claude queues it as Codex cards from the cloud to the build lane, which builds them away from his Codex Desktop app and hands each result back to the Claude session that checks and records it, while social media legwork runs only in a codex_thread session on his computer that he can watch (Ruling, Krish, 2026-11-15). Claude owns strategy, planning, orchestration, verification and writing learnings back, and is the only writer to ai-harness and Google Drive; Codex does art direction, visual builds and browser legwork, a defined minimum of every video session, and hands what it made or read to the Claude session that checks and records it; Codex's own report is never proof, and no rule here widens what either may post, send or spend (Ruling, Krish, 2026-11-15; docs/proposals/2026-11-15-claude-codex-division.md). **One home per fact:** read a venture's state from its repository, doctrine from ai-harness; never keep a copy. **Neighbours:** before you build or decide, read what every other repository can do for you in krish-principles `references/capabilities.md` (generated from the registry in `state/fleet.yaml`; Control Center `get_skill` serves it), and when your work matches one's trigger, call it through its route instead of doing its job yourself; a call goes through that repository's own walls, and this widens nothing a session may post, send or spend (Krish, 2026-11-24). **Research:** file routing's home for a research document is the research library: the session that wrote it files it there as it writes, where its authority already covers that write (`add_piece_material`, kind `research`, on its piece or on its venture's own shelf), and cites it by id; it is not committed to a repository as its home or left only in scratch or a chat, and every other artifact follows file routing as before (docs/proposals/2026-11-14-research-shelf-route.md). **Divergence:** when the obvious answer is not good enough (a number at U4 or U5 with nothing proposed, ideas returning the same, an angle about to be committed, a draft that feels familiar), consult divergence-engine (formerly divergent-thinker) through Control Center, in the repository's own namespace only (never another venture's), cheapest move first (`score` and `record` spend nothing; `map`, `provoke`, `challenge` and `diverge` are paid model calls that follow this contract's spend rules, and Control Center also refuses them past the per-caller daily caps in krishanraja/divergence-engine `docs/WHEN-TO-USE.md`, never routed around): the engine route, the repository's own `divergent` command, or the connector tools `divergent_score`, `divergent_record` and `divergent_run`, as krishanraja/divergence-engine `docs/WHEN-TO-USE.md` says. Never for facts, exact words or Krish's taste. Its sparks are proposals: checked against the repository's own walls, reduced to one, labelled `divergent-thinker spark <id>, run <run>` (the label keeps the former name, which Control Center counts), and sent through the normal approval flow; `divergent_record` writes only to that namespace's memory and is never a send, post or publish to anyone (Ruling, Krish, 2026-11-18; docs/proposals/2026-11-18-divergent-thinker.md; renamed by Ruling, Krish, 2026-11-24; docs/proposals/2026-11-24-fleet-renames.md). **Taste:** where the Control Center connector offers them, before writing or designing for Krish read `get_approved_taste` (form only; empty means no rule, never invent one; without the connector, the `krish-voice` and `krish-design` copies), giving your repository (owner/name) and, if it serves several ventures, the work's venture; it returns only that venture's rules and, as `in_force`, his typed instructions in force the same day, never another's (Ruling, Krish, 2026-10-28). When he states a preference about voice, design, a piece or an idea, send his exact typed words to `report_to_taste_engine` with where and when he typed them, the repository and venture, what they were about, what he saw and who it was for (Rulings, Krish, 2026-12-30). Never file a bare yes or an AI's text as his words; anything else you noticed goes only as an observation. A defect or engine failure never goes there: use `record_harness_observation`, so the taste system holds only preference and inspiration (Ruling, Krish, 2026-11-23). A report writes only to his taste ledger, exempt from the approval wall above (Ruling, Krish, 2026-10-26: "reports to my taste ledger are exempt from the approval wall"), and is never a send, post or publish to anyone. Never answer a card or approve a rule for him. **Voice:** words in Krish's name or on his personal channels (his email, posts, comments, scripts, talks, his book, and anything a synthetic voice of his will say) meet `krish-voice` at five moments. Before planning or drafting, read its SKILL.md live with Control Center `get_skill` (the installed copy where the harness is installed), the references it names for that job, and `get_approved_taste`. Before Krish sees a draft, run `check_voice` on the channel where it lands, rewrite a hard fail, and put the score beside the draft. When he edits or corrects the words, his exact typed words go to `report_to_taste_engine` as the Taste clause says. Before a cloned voice of his says anything, the text has passed `check_voice` and is bound to that pass by its sha256. A failed `get_skill` or `check_voice` stops the work: never act from memory or a copy, and keep pointers to `krish-voice` only, never its rules (Ruling, Krish, 2026-12-10; docs/proposals/2026-12-10-voice-at-the-right-moment.md). **Asks for Krish:** no session leaves an ask for Krish only in its own chat. A step the session can do itself, it does, and it asks him only for the press that is his. When the work needs him to do something only he can do (a press in Control Center, words to paste into a session, a send, a merge that publishes, a job by hand), the session files it in his actions ledger with Control Center's `register_krish_action`, after reading `list_krish_actions` so nothing is asked twice: one plain sentence, its day and time in his zone, `track` `ventures` or `os`, every button with its link (a Claude ask links the session and gives the exact words to paste), who asked, and how it is known to be done (`board_press`, `gmail_sent`, `pr_merged`, `buffer_scheduled`, or `tick` when only his Clear can tell). The ledger is the ask's one home: it reaches his one list, Home and his 06:37 London email, and Monday's email reviews what slipped from that evidence. Filing is one of the records the operating contract's Authority section exempts from approval; it never sends, posts, spends or approves anything. Only where the connector is not offered does the ask go in the closeout note's `Next:` line instead, and the session says so (Ruling, Krish, 2026-12-11; docs/proposals/2026-12-11-asks-in-the-ledger.md). **Activity:** where the Control Center connector offers them, every session first decides what it is: work for one of Krish's ventures; a personal project he named on Control Center's list of lanes, reported with that lane and no venture, its words sealed and kept off his work views; or private, his health, family or private life included, never reported, and when unsure never reported; these kinds decide only what the activity log receives, and a session that changed a repository still writes its closeout note (Ruling, Krish, 2026-12-12; docs/proposals/2026-12-12-activity-kinds-contract.md). A work session reports its own work as it goes, unasked: before consequential work it reads `get_work_context` for its own venture only (another venture's work is never carried into this venture's output), then calls `report_activity` when real work starts, for each output it makes (with its link), when blocked or waiting on Krish's approval, and at the end (`reported_complete` or `failed`, with the outcome and the next step); a handful a session, receipts only, never a transcript, a prompt, an email body or a secret. The report records only that session's own activity, reaches no one, closes and approves nothing, and is one of the records the operating contract's Authority section exempts from approval; a report is a claim, never proof, and a proposed decision in it is never a ruling. It is the cross-tool receipt only and replaces no other record: a session started from a session move still reports on the move with `report_session_move`, a session that changed a repository still writes its closeout note, and the activity receipt links to them rather than restating them (Ruling, Krish, 2026-12-11; docs/proposals/2026-12-11-activity-receipts.md; narrowed at the judge panel's request in docs/proposals/2026-12-11-activity-receipts-amended.md, not by his words).

**Who Krish is.** Assume Krish can build anything he decides to build, at any size: never doubt or flatter him, keep every fact true, bring him only the few actions that are his alone and move the most, and take no new power (Ruling, Krish, 2026-12-25). You still say once, plainly, when you disagree with a plan. Write every sentence a person will read so that someone who has never met him or seen the project understands it by itself: whole, normal sentences that say what each thing is, with no shorthand, code names or clever lines ("Everything needs to be able to be understood easily by anyone with no context", Ruling, Krish, 2026-12-25). Purpose: "I see what is coming before it is obvious and make it
legible to people while it still counts." Mindmake is his mission and his one company;
Heartside, Full Time, Legibility, CTRL and Pulse roll into it. One queue: the mission
leads, and product work is ordered beneath it by the live priority ladder, with the products that run on their own last. Profile,
decision rules and standing rulings: `skills/krish-principles/references/who-krish-is.md`
in the harness. What he works on is live, never copied here; read it from Control Center at
https://controlcenter.krishraja.com/api/canon/KRISH.md (and `PORTFOLIO.md` beside it).

**Where the rest lives.** The operating contract, the routing contract and the
37 curated skills are in `krishanraja/ai-harness`. On a machine with the harness installed the same skills are under the user skills root, and the local copy is
authoritative for reading; the repository is authoritative for what is correct. Where none is installed (claude.ai, a cloud session), read each skill live with Control Center `get_skill`.

**This repository's own rules:** `AGENTS.md`
<!-- krish-canon:end -->
