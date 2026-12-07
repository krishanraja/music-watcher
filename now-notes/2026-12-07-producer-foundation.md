# 2026-12-07: producer foundation (phase 1, offline)

Status: `src/trackcard/producer/` prepares bounded production plans from a v1 brief and one person's accepted rules,
imports candidates by hand with lineage, and records keep, reject or refine without touching taste. Suno and Splice lead,
Soundverse is catalogued as a deferred precise-edit lane (Ruling, Krish, 2026-12-07). No provider is called; nothing but a
free read can dispatch. `trackcard produce ...`, MCP `read_production_context` and `prepare_production_plan`; 22 new
tests, 181 in the fast suite. Battle test: ten trials in code, a public ledger, `trackcard produce trials|record|compare`,
and the next trial returned by every `read_production_context`; 198 tests pass. Architecture v1.1 and the provider catalogue are in `docs/producer/`. The canon-rendered
North Star block in AGENTS.md still says "not set"; that text comes from ai-harness and needs a change there.
Next: run the battle test (`docs/producer/BATTLE_TEST.md`; `trackcard produce trials` shows the board, T0 passed).
T2 is the first that needs Krish: his exact yes (Suno account, the idea's sha256, maximum credits) for one upload of an
owned 20 to 60 s idea and one `audio-covers-create` call, measured and recorded with `trackcard produce record`.
T1 (free Splice search) waits only for the engine's first real brief.
North Star check (2026-12-07): holds.
