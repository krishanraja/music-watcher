# 2026-12-07: producer foundation (phase 1, offline)

Status: `src/trackcard/producer/` prepares bounded production plans from a v1 brief and one person's accepted rules,
imports candidates by hand with lineage, and records keep, reject or refine without touching taste. Suno and Splice lead,
Soundverse is catalogued as a deferred precise-edit lane (Ruling, Krish, 2026-12-07). No provider is called; nothing but a
free read can dispatch. `trackcard produce ...`, MCP `read_production_context` and `prepare_production_plan`; 22 new
tests, 181 in the fast suite. Architecture v1.1 and the provider catalogue are in `docs/producer/`. The canon-rendered
North Star block in AGENTS.md still says "not set"; that text comes from ai-harness and needs a change there.
Next: with Krish's exact yes (account, file hash, maximum credits), run the Suno pilot: one upload of an owned 20 to 60 s
idea, one `audio-covers-create` call (2 candidates), measured with the free `audio-analysis`, imported with
`trackcard produce import` and decided with `trackcard produce decide`.
North Star check (2026-12-07): holds.
