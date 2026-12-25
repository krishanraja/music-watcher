# Decisions

What was decided in this repository, when, by whom, and where it is enforced. Each entry comes from a fact already on
record (a commit, `NOW.md`, `AGENTS.md` or another doc here) and names it. Krish's and Calvin's taste rules are not listed
here: they live only in [`taste/APPROVED.md`](../taste/APPROVED.md) and [`taste/calvin/APPROVED.md`](../taste/calvin/APPROVED.md).

New entries go at the bottom, dated, with the source. A ruling is quoted as Krish typed it.

| Date | Decision | Who | Source | Held by |
|---|---|---|---|---|
| 2026-11-05 | trackcard runs locally: no uploads, no API keys; audio is never committed. | Krish's request | `9e4f1a4`, README | `.gitignore` (every audio type) |
| 2026-11-06 | The producer can state tempo and key (`--bpm`, `--key`, and the MCP `bpm` and `key`); the card shows them beside what was measured. | Calibrated on Krish's ear check of Closure | `ff49fa2` | `src/trackcard/cli.py`, `src/trackcard/mcp_server.py` |
| 2026-11-06 | The main drop is chosen by arrangement (the last drop with a run-up before the final 15%), not by loudness or layer count. | Calibrated on Krish's ear check of Latin Beat | `1ca7af1` | `src/trackcard/events.py`, `tests/test_events.py` |
| 2026-11-06 | Ear checks are committed as `taste/ear-checks.json` (names, tempos, keys, times; never audio), overlaid by a private `tests/fixtures/truth.json`. | Session, for the slow tests | `9e9eab0` | `pytest -m slow` |
| 2026-11-13 | Media comes through content-watcher; full tracks over 30 s previews when the question is arrangement; every taste claim says where it came from. | Krish's agent instructions | `0391233`, AGENTS.md | AGENTS.md |
| 2026-11-13 | The Music Brain: a fixed vocabulary, one evidence log of their own words, at most 3 frozen proposals a week, and rules only in `APPROVED.md`, accepted by Krish one at a time. | Krish | `91c480b`, AGENTS.md | `trackcard brain check` (CI, `checks.yml`) |
| 2026-11-14 | Sessions use the worker by default; a cloud session says the worker is unreachable. | Krish's request | `230a1e0`, AGENTS.md | AGENTS.md |
| 2026-11-14 | music-watcher joins the fleet with a North Star stub, a `NOW.md` and a fleet entry. "Add music-watcher to the fleet". | Ruling, Krish | `8c0b651` | ai-harness `state/fleet.yaml` |
| 2026-11-14 | The North Star is not set; only Krish sets it. His words on its purpose are in `docs/NORTH_STAR.md`. | Krish | [`NORTH_STAR.md`](NORTH_STAR.md) | the auditor's vision check |
| 2026-11-15 | Calvin has his own Music Brain (`taste/calvin/`): only Calvin's words count there, Calvin decides Calvin's claims, and one shared evidence log and vocabulary serve both. | Krish's request | `b0f74c1`, AGENTS.md | `trackcard brain check --taste taste/calvin` (CI) |
| 2026-11-16 | Production records live in this repository, through the engine's own pull request. | Ruling, Krish | `ce4affb` | `src/trackcard/engine/run.py` |
| 2026-11-16 | The Music Production › Inspiration folder replaces Music Inspo; the Inspo watcher's timer is disabled when the engine's is enabled. Its cards stay. | Ruling, Krish | `ce4affb`, [`engine/README.md`](../engine/README.md) | waiting on the worker switch-over (`NOW.md`) |
| 2026-11-16 | The repository stays public, so no audio, Drive id, folder id, email or private link ever reaches a commit, PR or log; a gate checks before every engine commit. | Krish's choice, recorded in the roadmap | `ce4affb`, [`ROADMAP.md`](ROADMAP.md) | `src/trackcard/engine/privacy.py` (`scan`) |
| 2026-11-16 | The roadmap is Claude's proposal, not set or ordered by Krish. | Session | [`ROADMAP.md`](ROADMAP.md) | the roadmap's own status line |
| 2026-11-29 | The direct yt-dlp SoundCloud search (`scsearch5`) in the engine and the Inspo watcher is the one deliberate exception to fetching through content-watcher, which has no SoundCloud route. | Session, recorded in AGENTS.md | `b7cb95f` | AGENTS.md |
| 2026-11-29 | The Inspo watcher keys its ledgers by a hash of the Drive id, never the id. | Session | `b7cb95f` | `tests/test_inspo_watch.py` |
| 2026-11-29 | `trackcard mcp` gains two read-only tools, `read_brief` and `read_approved`, which label each brain's rules and refuse paths outside the checkout. | Session | `b7cb95f` | `tests/test_cli_mcp.py` |
| 2026-11-29 | The weekly branch sweep is carried here as a byte-for-byte copy of ai-harness's. | The fleet canon (Ruling, Krish, 2026-11-15) | this change | `.github/workflows/branch-sweep.yml` |
| 2026-11-29 | The North Star is set: 90% of new bounces get a production brief within a day of the drop, by 2027-02-22. Krish: "you set 3". | Ruling, Krish | [`NORTH_STAR.md`](NORTH_STAR.md) | `NOW.md` state line |
| 2026-12-07 | A private producer joins the repository: offline plans first, Suno and Splice lead, Soundverse only for precise edits, nothing paid or uploaded without that session's yes. "Suno, Splice as priority. Will test soundverse only if you deem it highly additive". | Ruling, Krish | [`producer/ARCHITECTURE.md`](producer/ARCHITECTURE.md) | `src/trackcard/producer/policy.py`, `tests/test_producer.py` |
| 2026-12-11 | The studio brief lives in this repository: talk first, then taps; first spend is a 2-credit sound. | Ruling, Krish | `5415c03` | `.claude/skills/studio-brief/`, `tests/test_studio_brief.py` |
| 2026-12-25 | The key is read with a constant-Q pitch profile and a key profile made from electronic music, with a small lean to minor, because that put the right key first on 59.2% of 309 held-out labelled tracks against 46.3% for the earlier method. The lean is set so "major" is answered as often as it is true, not for the highest score. | Session, on Krish's "10x this repo" | [`KEY_BENCHMARK.md`](KEY_BENCHMARK.md), `key-benchmark.json` | `tests/test_key_benchmark.py`, `tools/key_benchmark.py` |
