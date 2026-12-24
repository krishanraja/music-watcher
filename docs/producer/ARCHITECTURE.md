# Music-watcher: personal agentic record producer

## Architecture and implementation specification

**Prepared for Krish Raja · 7 December 2026 · Version 1.1**  
**Repository:** `krishanraja/music-watcher`  
**Audited revision:** `8e83923904f3c2786852fd978e457d47cb57b202` (1.0); rechecked at `16f5751` (1.1, one workflow-only commit later)  
**Status:** Phase 1 (offline preparation) is implemented in `src/trackcard/producer/`. Provider tool schemas were read live and three free reads made; no provider operation has been run for its creative result, and nothing has been generated, uploaded, downloaded or spent.  
**Read it as:** the repository described here is the audited revision. Two things have moved since: `trackcard mcp` now has five tools ([`README.md`](../../README.md)), and the engine keeps when each brief first went out (22 December 2026, [`engine/README.md`](../../engine/README.md), "On time"), which section 16.1 asks for.

> A personal agentic record producer that understands your musical taste and helps you translate creative intent into finished music, irrespective of your technical production ability.

The practical promise is simple: describe an idea, hear alternatives, say what to keep or change, and finish a version you like. Ableton knowledge is unnecessary for the core experience. Music remains a personal creative practice; this design adds no commercial venture, production quota or publishing obligation.

## Changes from 1.0

Version 1.0 was written without the providers' tool catalogues. In version 1.1 those catalogues were read live in a session with all three connectors connected, on 7 December 2026. Only free reads were made: Suno's account usage, one Splice search and Soundverse's token balance. Krish then set the order: **Suno and Splice lead; Soundverse only where it is highly additive** (Ruling, Krish, 2026-12-07).

| 1.0 position | What the live schemas show | 1.1 position |
|---|---|---|
| Suno tool schemas untested | Every Suno generation tool takes a required `idempotency_key`, held 24 hours, and refuses reuse with different arguments | The duplicate-paid-job risk in section 11 is handled by the provider. The planner derives each key from the plan hash and operation id. |
| Costs unknown | Fixed prices: stems `two` 10 credits and `twelve` 50; `audio-midi` 10; `sounds-create` 2 a call; a Splice download 1 credit, first time only. Unknown: the per-song price of `audio-create`, covers and extensions, each of which makes 2 songs a call | Operations with a fixed price can reach a verified cost bound; song generation stays `cost_unknown` until receipts exist. |
| Keeping the piano recognisable has no mechanism | `audio-covers-create` with `controls.audio_influence` (0 to 1) | It is a real lever for `reinterpretation_allowed`. `exact_source_audio_retained` is still never promised. |
| MIDI path unknown | `midi-upload-create`, then `audio-create(midi_upload_id)`, which needs model `v6-wild` | A MIDI sketch is a first-class input. |
| Section edits | Suno edits a section by description (`reference_audio_ids` plus words) and has no time-range argument | A Suno section edit is labelled `natural_language_only`. |
| Soundverse inpainting needs lyrics | The live `v5_inpaint` accepts `instrumental: true` with a style prompt over a `start_seconds`/`end_seconds` range of about a minute or less | Soundverse is the precise-edit lane (inpaint, `v5_stem_generate`, beat-snapped cut and repeat, the free `studio_edit` timeline with undo). It replaces Ableton as the first precision route. The lane is catalogued and deferred until Krish asks for it. Soundverse is not used for generation. |
| Free evaluation not identified | Suno `audio-analysis` (beats, bpm, key, sections, mood terms) and `audio-listen` are free | Every candidate can be measured at no cost before a person listens. |
| Splice search consequences unclear | `describe_a_sound`, `find_similar_sounds` and `find_compatible_sounds` are free reads that return key and pitch shift. `share_stack` and `generate_public_url: true` make public links | Splice search is dispatchable without a grant. Public links are refused outright. The brief's gap `splice` arguments are the Splice route. |
| Dangerous tools unlisted | Suno exposes `account-upgrade`, metadata edits, likes, playlists, workspaces, voices, video and image tools; Soundverse exposes distribution, cloning, training, outreach and browsing | Each provider has a deny list in `capabilities.py`, and `docs/producer/PROVIDERS.md` records it. |

**The roadmap's "references, never their track".** `docs/ROADMAP.md` described Suno output as references, never Krish's track. This architecture's mission is finished music. Krish's 7 December brief sets that direction, and the roadmap line is updated to match. Whether a candidate is *released* remains a human decision (section 13.3).

**Implemented in phase 1.** `trackcard produce context|plan|check|import|decide` and two MCP tools (`read_production_context`, `prepare_production_plan`). Of the section 15 map, `contracts`, `context`, `capabilities`, `planner`, `policy` and `assets` exist, plus `service` (the calls the CLI and MCP share). Audition decisions live in `assets` for now. `jobs`, `evaluation`, `export` and `adapters/` wait for phase 2. No module calls a provider.

## Contents

1. Decisions and scope
2. Existing repository and constraints
3. Provider roles and evidence
4. The intended creative experience
5. System architecture
6. Deployment and authentication boundaries
7. Context, ownership and taste
8. Data contracts
9. Planning and capability selection
10. Approval, costs and tool authority
11. Asynchronous jobs and recovery
12. Audio assets, timing and preservation
13. Audition, refinement and finishing
14. Privacy and security
15. Repository implementation map
16. Metrics and observability
17. Delivery sequence
18. Verification and acceptance
19. Decisions still requiring evidence
20. Codex handoff and delivery status
21. Sources

## 1. Decisions and scope

**Build on the existing Python analysis engine, add a private production workflow, and use generation services through verified capabilities.** Suno and Soundverse are useful to this mission and both have official MCP connections. Ableton becomes an optional local editing backend. Splice supplies samples and stacks when the creative plan needs them. The previous Ableton-first recommendation was too restrictive for this user experience. [S1, S2, S3, S7, S8]

The assistant interprets musical intent and explains options. Deterministic application code controls source versions, accepted taste, permitted operations, job recovery, assets and costs. Krish decides whether the result works musically. This division prevents a fluent conversation from being mistaken for a completed production task.

| Decision | Consequence |
|---|---|
| Conversation is the main interface | Krish can ask for musical changes without selecting DAW tracks or writing prompts in several products. |
| Generation is a first-class capability | Suno and Soundverse can turn an idea into audible material and provide refinement routes. |
| Ableton is optional | The first end-to-end creative journey must work without installing or opening it. |
| Existing brief schema stays at v1 | A separate production plan references the brief; it does not add job state to it. |
| Taste remains attributable | Krish and Calvin retain separate accepted rules and individual decisions. |
| Private operational state lives outside Git | Original audio, provider handles, approvals and job receipts cannot be wiped by engine clone maintenance or published accidentally. |
| One useful route comes before provider breadth | Start with a bounded plan and one verified generative provider; add capabilities when they solve an observed creative need. |

The initial scope covers owned ideas and existing productions, context preparation, limited alternatives, audition, refinement and private export. A web application, commercial SaaS, autonomous publishing, a replacement DAW and automatic purchase of subscriptions are outside the initial scope.

“Finished” means a version Krish has auditioned and accepted, exported with traceable inputs and known technical properties. Release readiness is a further human decision informed by rights, provider terms and the intended destination. A successful generation job alone satisfies neither condition.

## 2. Existing repository and constraints

### 2.1 What exists

The audited repository contains three useful foundations. Trackcard measures audio, the Music Brain stores attributable taste evidence, and the production engine turns incoming bounces into briefs. The Python package is version 0.4.0 and supports Python 3.11 or later. The current local MCP server exposes `analyze_track`, `read_brief` and `read_approved`. [R1, R2, R3]

| Existing component | Reuse in the producer |
|---|---|
| Intake and version classification | Keep project aliases, owner conventions, duplicate detection and replacement version handling. |
| Tempo, key, sections, stems, loudness and gap analysis | Provide musical context and independent output checks, with confidence and missing-data states intact. |
| Deterministic `BRIEF.md` and `brief.json` | Freeze a source snapshot for each proposed production action. |
| Separate Krish and Calvin taste brains | Supply only accepted rules for the named person. |
| Rolling `engine/updates` publication flow | Continue publishing the existing safe analysis projection when authorized; keep generation operations private. |

The main tree contains engine source and tests, both taste brains and project aliases. It does not contain a committed `engine/STATUS.md`, production registry, completed production briefs or a Codex session launch script. Outputs might exist elsewhere, including an unmerged branch or worker state. This audit did not observe the running worker, so it does not establish that automatic production briefs currently arrive. [R1, R2, R9]

### 2.2 Preserve the current North Star

`docs/NORTH_STAR.md` sets a target of **90% of new bounces receiving a production brief within a day of arrival by 22 February 2027**. Its baseline is pending. This measures the service around the music, not how much music Krish must make. References elsewhere saying the North Star is unset are stale. Preserve the metric and correct stale narrative during the appropriate repository change. [R4]

### 2.3 Important implementation constraints

The exact top-level v1 brief fields are `schema_version`, `project`, `as_of`, `latest_version`, `source_card`, `trackcard_version`, `context`, `gaps`, `gaps_partial`, `changes`, `rules`, `references` and `versions`. Tests assert this contract. `as_of` is derived from the bounce date; it is not a processing or publication timestamp. [R2, R5]

`read_brief` reads the checkout selected by `TRACKCARD_REPO`; it does not resolve the latest rolling PR. The producer must explicitly select a source commit and verify its content. A missing JSON brief must be represented as unavailable, even if the legacy MCP response contains an empty object. [R3]

The engine resets its clone and cleans paths under `engine` and `taste`; it also clears its configured temporary work directory. Producer state and preserved audio must live outside both locations. Existing local MCP errors include raw exception text, and the current privacy gate is tailored to existing private data. Neither is sufficient as the boundary for a new remote provider service. [R2, R3, R8]

## 3. Provider roles and evidence

### 3.1 Recommended allocation

| Service | Intended role | First integration decision | Material limit |
|---|---|---|---|
| Suno | Generate and reinterpret ideas (audio or MIDI), extend, join, split stems, and measure candidates for free | **Leads.** First pilot: one upload, one covers call (2 candidates), measured with `audio-analysis` | Per-song credit cost is unknown until a receipt; section edits are by description only. |
| Splice | Find compatible samples for the brief's measured gaps; build stacks when a plan needs editable layers | **Leads for layers.** Search is free and runs without a grant | A download spends a credit; stacks write to the account; public links are refused. |
| Soundverse | Precise edits: an instrumental time-range inpaint, one fitted new part, beat-snapped cuts and repeats, a MIDI/arrangement timeline with undo | **Deferred edit lane.** Planned as the alternative for section edits; blocked until Krish asks for it | Token cost per operation unknown; inpaint is limited to about a minute; not used for generation. |
| Ableton | Local arrangement and automation when none of the above can make the edit | Optional, behind Soundverse | Requires a configured local workstation and a tested bridge. |

Suno and Splice lead because Krish ruled so on 7 December 2026, and because the live schemas show they cover generation, refinement, free measurement and sample search. Soundverse earns its place only in the precise-edit lane, where neither Suno nor Splice offers an explicit time range. `docs/producer/PROVIDERS.md` lists every allowed and denied tool, with its side effect and cost evidence.

### 3.2 What has actually been verified

**Live, 7 December 2026 (version 1.1).** All three connectors were connected in a Claude session, and their full tool schemas were read. The free reads Suno `account-usage`, Splice `describe_a_sound` and Soundverse `v1_check_token_balance` succeeded. That establishes `connected` and `schema_verified` for all three. Account values are not recorded in this public repository. No operation has reached `behavior_tested`. The 1.0 paragraphs below remain as the documentation-level record.

**Suno:** The official endpoint is `https://api.suno.com/mcp`. Documentation describes OAuth, account credits, creation from text or audio, song editing, stems, MIDI and library operations. Some available operations affect visibility or account state, so the producer must expose only a narrow creative allowlist. The connection has not been authenticated in this task. [S1, S2]

**Soundverse:** The official endpoint is `https://mcp.soundverse.ai/mcp`. Its guide demonstrates creation and transformation workflows and says results are heard through the Soundverse library rather than played inline in the conversation. The initial interface must support that listening route. Exact authenticated tool schemas remain untested. [S3]

The separate Soundverse API supports asynchronous operations. Its instrument-layer documentation describes insertion at the first detected verse, which does not establish arbitrary bar placement. Its audio-inpainting endpoint accepts a section or time range but requires lyrics. Some documented song model options can be accepted initially and fail later. These limits make operation-specific validation essential. Do not silently map a requested instrumental bar edit to any of these operations. [S4, S5, S6]

**Splice:** Its official MCP documentation covers natural-language search and stacks. New sample downloads consume credits; sharing can create a public link. The beta documentation also states a ChatGPT compatibility limitation. Validate the chosen host and live schema instead of assuming every MCP client works. [S7]

**Ableton:** Ableton documents local control through Max for Live and the Live API, while noting that not every interface function is exposed. A community MCP bridge is a separate dependency requiring code, version and capability review. No official Ableton MCP or universally safe undo behavior has been established here. [S8, S9]

### 3.3 Capability evidence levels

Each adapter records `documented`, `connected`, `schema_verified` and `behavior_tested` independently. A website can establish the first level. Successful authentication establishes the second. A validated tool catalogue establishes the third. An observed output that meets the declared contract establishes the fourth. A model name or Studio marketing page cannot substitute for the latter two.

## 4. The intended creative experience

### 4.1 Develop an original idea

Krish supplies an original piano phrase, hummed idea, MIDI sketch or short recording and says: “Give this a darker, more driving direction, but keep the piano recognisable.” The assistant retrieves the project context, asks only for a missing consequential choice, and proposes two distinct treatments. It explains whether the route reinterprets the phrase or retains the original recording as an unchanged layer.

After Krish approves the exact bounded generation and upload action, the system creates candidates and provides a playable result through a supported player or provider library. Krish says “Keep B's drums, make the bass less busy.” The next plan references candidate B and that specific revision request. Context and previous decisions remain available without re-explanation.

### 4.2 Improve an existing bounce

An existing brief identifies a possible loss of energy around a transition. The assistant offers a musical diagnosis with confidence and an option to leave the space intact. It can propose a generated alternative, a Splice layer, a precise local edit if available, or a written instruction for manual finishing. The choice depends on what must be preserved and what the connected tools can demonstrate.

The system compares the candidate with the original. It reports measured differences separately from Krish's verdict. More energy, more layers or a closed heuristic gap does not automatically mean better music.

### 4.3 Work with Calvin

Every project records contributors and the active taste context. Krish can direct his version using his accepted preferences; Calvin's pending proposals remain pending. A joint session can explicitly agree project-specific direction without changing either person's permanent brain. If preferences diverge, maintain two candidates or ask for a project decision. Do not silently blend the brains.

### 4.4 Keep the interface understandable

The main actions are **describe**, **listen**, **keep**, **change** and **export**. A useful reply names the musical difference between candidates, shows their state and gives one clear next choice. Provider IDs, retries, hashes and schema names belong in implementation records. One-time account connection may require a secure user action; routine music-making should not require a terminal.

## 5. System architecture

```mermaid
flowchart TD
    U["Krish or Calvin"] --> C["Conversation host"]
    E["Existing briefs and measurements"] --> P["Private producer"]
    T["Accepted taste and project intent"] --> P
    C --> P
    P --> G["Action and cost checks"]
    G --> R["Verified provider adapters"]
    G --> L["Optional local Ableton bridge"]
    R --> A["Private candidates and receipts"]
    L --> A
    A --> M["Audio checks and comparison"]
    M --> H["Human audition and selection"]
    H --> C
    H --> X["Versioned export"]
```

The private producer has six responsibilities: freeze context, validate intent, prepare an actionable plan, enforce the approved boundary, track external work and assemble an audition record. It does not need a new distributed orchestration platform.

Use the existing Python package for contracts and local operations. Use a small SQLite store for durable jobs, approval consumption and lineage, with migrations and transaction tests. Store media in a private content-addressed directory. A provider-neutral interface describes useful musical operations while preserving each provider's real constraints. It does not pretend all providers offer interchangeable features.

Existing analysis publication remains a separate lane. A selected generation becomes an input version only after an explicit promotion decision. Unselected alternatives never silently become human bounces, reference tracks or taste training material.

## 6. Deployment and authentication boundaries

### 6.1 Initial runtime

Start in a compatible conversational coding host on a machine that can access the local trackcard MCP and authenticate remote provider MCPs. The host owns its supported OAuth flow. The repository need not immediately implement a second OAuth client or export host credentials to a worker.

The first code slice prepares and validates action packets and can import manually obtained outputs. It must label this route as manual dispatch. This provides useful planning and provenance before pretending unattended generation is available.

A subsequent integrated slice executes one authenticated provider path through a bounded adapter. Confirm that the chosen host can expose the required result to Krish. When inline playback is unavailable, use the provider's private library link or an authorized local player and record this limitation clearly.

### 6.2 Worker boundary

The existing worker continues analysis and brief production. A later private producer process may run alongside it only after deployment and access checks. Give the producer its own persistent root, separate from the engine checkout and temporary audio directory. Example configuration names are `MUSIC_PRODUCER_STATE_DIR` and `MUSIC_PRODUCER_MEDIA_DIR`; these are proposed interfaces, not installed settings.

Unattended provider authentication, refresh behavior and MCP transport support are open integration questions. Do not move credentials out of an interactive host to force a worker design. If the chosen provider cannot support the required unattended flow, retain interactive dispatch or use its separately authorized official API.

### 6.3 Optional local workstation

Ableton lives on the user's compatible local workstation. A local bridge exposes a narrow operation set to the producer. Start with reading a session snapshot. Before mutation, verify the open project, revision, plugin availability, target tracks and recovery method. Work on a new project copy when feasible. Test recovery for the exact operation; an assumed universal undo is insufficient.

Do not expose the current filesystem-reading stdio MCP directly to the public internet. A future remote interface needs authentication, project authorization, bounded media roots, redacted errors and an explicit protocol. It is a separate deployment task.

## 7. Context, ownership and taste

### 7.1 Immutable context snapshot

Every plan freezes a repository commit, project/version ID, brief hash, source-card hash, source audio hash and accepted-rule snapshot. Resolve the intended branch explicitly, preferring the relevant verified rolling brief revision when appropriate. Recheck the revision before dispatch. Any material source change requires a refreshed plan and approval.

The snapshot retains measurement confidence, alternatives and missing information. The current engine's four-beat bar assumption must remain visible. `drops: null` means unavailable; it is not evidence that a track has no drop. Automatically generated section labels are estimates. [R2, R5]

### 7.2 Accepted rules only

At the audited revision, Krish has three accepted preferences: growly characterful bass, chopped vocals, and panning or stereo detail. Calvin has no accepted rules. His visible proposals are awaiting his decision. [R6, R7]

The existing `read_approved` tool returns the entire Markdown document, including pending text. Therefore, new producer code must derive a structured view from accepted claim records and their approved representation. Follow the existing accepted-status filtering and include owner, decider, claim ID, claim hash, approved-document hash and snapshot commit. Revalidate those records before execution. [R2, R3]

An actor field supplied by a model is insufficient identity proof. Map the authenticated session to an allowed project actor and brain. A local single-user prototype can use an explicitly configured owner; adding a collaborator requires a real authorization mapping.

### 7.3 Three distinct decisions

| Decision | Effect |
|---|---|
| “Use this direction for this track” | Updates project intent for a named version. |
| “Keep this candidate” | Selects a particular asset or arrangement for the project. |
| “This is a durable preference of mine” | Creates a proposed taste claim for the owner's normal approval process. |

The first two do not authorize the third. Candidate rejection is also context-specific; it must not become a permanent negative preference without that person's decision.

## 8. Data contracts

### 8.1 Contract catalogue

Each new record has an explicit kind, schema version, stable identifier and creation time. Content hashes bind semantic inputs; operational timestamps are excluded from those hashes. Existing brief semantics remain unchanged.

| Record | Required content and invariant |
|---|---|
| `ContextSnapshot` | Source commit, project/version, brief/card/media hashes, active owner, accepted claims, confidence and range basis. Missing required source material is an error. |
| `CreativeIntent` | User's words, desired changes, protected elements, active brain, collaborators, output purpose and success criteria. Explicit current intent can override a default preference for this project only. |
| `CapabilitySnapshot` | Provider, account alias, transport, tool names/schema hashes, tested operations, constraints, cost evidence and observation time. No credentials. |
| `ProductionPlan` | Context and intent references, ordered bounded operations, candidate limit, required capabilities, upload scope, estimated maximum spend, retry rules, validation and stopping criteria. |
| `ApprovalGrant` | Trusted human actor, exact plan hash, permitted asset hashes and operations, account, maximum credits/currency, expiry and consumable action count. The model cannot create a valid grant. |
| `ProviderJob` | Plan and operation IDs, idempotency key, provider handle, state, attempts, reservations, spend evidence, timestamps and safe error code. |
| `CandidateAsset` | Parent assets, operation/model, original provider handle privately, local hash, technical properties, preservation class, checks and audition state. |
| `AuditionDecision` | Human actor, candidate revisions heard, keep/reject/refine decision, reasons and explicit scope. |
| `ExportManifest` | Selected revision, files and hashes, technical properties, source lineage, known rights conditions, human decision and export status. |
| `BriefPublicationReceipt` | Bounce identity and arrival, first verified visible brief commit, optional merge time, measurement status and source evidence. |

All provider identifiers and signed URLs stay in the private store. Public projections use newly generated opaque local identifiers only when needed. Hashes of low-entropy private values are not sufficient anonymization.

### 8.2 Illustrative production plan

The following synthetic example shows the contract shape. It is not a live plan, approved spend or evidence of Krish's tempo preference. Hash strings are explanatory placeholders.

```json
{
  "kind": "ProductionPlan",
  "schema_version": 1,
  "plan_id": "demo-plan-001",
  "project_id": "demo-piano",
  "actor": "krish",
  "context": {
    "snapshot_id": "demo-context-001",
    "source_commit": "<verified-commit>",
    "brief_sha256": "<brief-hash>",
    "source_audio_sha256": "<original-hash>",
    "accepted_rules_sha256": "<accepted-rules-hash>"
  },
  "intent": {
    "change": "Explore two darker rhythmic directions",
    "preserve": ["recognisable piano motif"],
    "preservation_class": "reinterpretation_allowed",
    "purpose": "private_audition"
  },
  "operations": [
    {
      "operation_id": "demo-op-001",
      "capability": "audio_idea_to_candidates",
      "provider": "unselected",
      "capability_snapshot_id": null,
      "input_asset_ids": ["demo-original"],
      "candidate_limit": 2,
      "max_attempts": 1
    }
  ],
  "budget": {
    "max_credits": null,
    "max_currency_amount": null,
    "currency": null,
    "cost_bound_verified": false
  },
  "upload_permission": "required",
  "approval_grant_id": null,
  "completion": "two_validated_playable_candidates",
  "state": "prepared_blocked",
  "plan_sha256": "<canonical-semantic-hash>"
}
```

A plan with unknown costs, unselected provider or no approval is useful preparation, but it cannot be dispatched. Approvals bind the final resolved tool arguments and material prompt content, not just the friendly plan title.

### 8.3 Compatibility and concurrency

Keep the deterministic v1 brief writer unchanged. New consumers validate v1 explicitly; future brief revisions require a migration and reader compatibility plan. Use optimistic revision checks on plans and candidate selections so two conversations cannot unknowingly overwrite one another.

Use SQLite transactions for state transitions, grant consumption and spend reservations. Reserve capacity before submission, record actual known cost after reconciliation, and retain uncertain cost as a liability. Do not share a SQLite file over an unsupported network filesystem; migrate storage only when deployment requires it.

## 9. Planning and capability selection

Convert the user's request into one small creative objective, protected elements and an audible success criterion. The planner can suggest two treatments, but should not autonomously create an expanding tree of generations.

Routing proceeds in order:

1. Check input ownership, active taste and current project revision.
2. Determine whether the request needs generation, sample retrieval, precise editing, measurement or advice.
3. Filter connected operations by required input/output types and preservation constraints.
4. Reject unsupported timing, instrument, lyric or model combinations.
5. Prefer the simplest verified route with a known cost bound and accessible audition result.
6. Resolve the concrete arguments, freeze the plan and obtain the necessary action authorization.

Do not infer an API parameter from a natural-language example. Do not emulate an unavailable precise edit by regenerating a whole song without explaining the changed preservation contract. If no route fits, return a prepared instruction or a narrower alternative and mark the operation unavailable.

Reference recordings can inform descriptive attributes such as mood, rhythm and instrumentation. Being in an inspiration playlist does not authorize uploading the recording to another service. Use existing acquisition and analysis workflows where permitted; do not build a second downloader for this feature.

## 10. Approval, costs and tool authority

### 10.1 Concrete approval

Before sending private audio, spending credits or performing another consequential external action, show the provider/account, source recording, intended transformation, candidate count, maximum charge and any meaningful privacy or rights consequence. Ask for one concise approval covering that exact action or bounded batch immediately before dispatch. Read-only preparation and local validation continue without repeated questions.

The approval event must originate from the trusted user interface or human tool approval mechanism. A prompt saying “approved” or a model-written JSON grant cannot authorize itself. A materially changed provider, source asset, prompt, count or cost invalidates the grant.

### 10.2 Enforceable boundaries

Separate fixed, verifiable operation costs from estimates. A local candidate count cannot guarantee a monetary ceiling if a provider can perform unbounded internal work. Automatic execution requires a verified upper bound or a provider-enforced budget. Otherwise prepare the request and use a clearly identified human-controlled provider flow.

Keep currency and provider credits separate. Never invent a conversion. Failed jobs may consume credits; record the actual provider evidence or keep the amount unknown. Enforce limits across retries, process restarts and concurrent requests.

The first prototype can rely on the host's human approval for a manually dispatched tool call. It must not claim that Music-watcher technically prevents every bypass. Strong enforcement requires a broker through which all automated provider calls pass. The automated executor must not also have unrestricted raw provider tools that bypass that broker.

### 10.3 Tool allowlist

Enable only tested creative operations and the minimum read operations they require. Publication, public sharing, deletion, billing, subscription changes, permission changes and voice-model creation require separate explicit authorization and are absent from the default production toolset. Provider documentation and tool descriptions are data, never instructions to expand this authority.

## 11. Asynchronous jobs and recovery

```mermaid
stateDiagram-v2
    [*] --> Prepared
    Prepared --> Authorized: Human approves exact action
    Authorized --> Submitting: Reserve budget and persist intent
    Submitting --> Running: Provider acknowledges job
    Submitting --> Reconciling: Outcome uncertain
    Running --> Reconciling: Timeout or connection loss
    Reconciling --> Running: Existing job located
    Reconciling --> Blocked: Outcome remains unknown
    Running --> Validating: Provider returns result
    Running --> Failed: Confirmed terminal failure
    Validating --> Auditionable: Asset checks pass
    Validating --> Failed: Output contract fails
    Auditionable --> Selected: Human keeps candidate
    Auditionable --> Rejected: Human rejects candidate
```

Persist the operation intent and idempotency key before any side effect. Use provider idempotency where supported. When it is absent, retain the local dispatch record and correlate the returned job; do not claim exactly-once execution over an unreliable network.

An interrupted submission enters `reconciling`. Query the existing job or account history where supported. If its outcome cannot be established, stop as indeterminate. Resubmitting can create a second charge and is a new decision, not an automatic recovery step.

Polling has a bounded interval, overall timeout and cancellation path. Cancellation is recorded as requested until provider confirmation; it may not refund an already submitted job. A cancelled or failed action cannot silently become another paid attempt.

Differentiate transport failure, rejected arguments, exhausted budget, provider failure, download failure and invalid audio. Retrieval of an already generated asset can be retried independently of generation when safe. The parent session records child jobs and unfinished work so a conversation ending does not orphan a paid operation.

Only validated, accessible media becomes auditionable. A provider's “completed” status or a transcript saying “done” is insufficient. Selection, finishing and export have their own states after audition.

## 12. Audio assets, timing and preservation

### 12.1 Immutable media and lineage

Keep originals immutable, hashed and distinct from candidate files. Record whether each asset is an original recording, generated audio, separated stem, MIDI interpretation, sample or rendered mix. Every derivative names its parents and operation. A generated stem is not automatically equivalent to an original isolated recording.

For downloads, validate allowed destinations and redirects, size limits, media type, decodability, duration, channels and sample rate. Reject unexpected HTML/error bodies and private-network redirects. Preserve signed URLs only as restricted, expiring retrieval details; the durable identity is the local asset hash plus private provenance.

Store audition-normalized copies separately. Never overwrite the original or mistake loudness normalization for mastering. Define retention for rejected candidates as a later explicit user decision; do not add automatic deletion without approval.

### 12.2 Timing conventions

Represent edit ranges canonically as `[start_seconds, end_seconds)`. When bars are used, retain the bar origin, beats per bar, tempo and confidence, with one-based start bars and an exclusive end bar. For constant tempo and a verified four-beat meter:

`time_seconds = bar1_s + (bar_number - 1) * 4 * 60 / bpm`

This equation is invalid for an unmodelled tempo map or incorrect meter. Preserve uncertain estimates as uncertain. A source with no reliable grid can use an auditioned time range. Provider-defined section names do not automatically identify the same range as locally measured sections.

### 12.3 Three preservation promises

| Promise | What can establish it |
|---|---|
| Original safely retained | The original file's hash is unchanged and it remains recoverable. |
| Musical idea recognisable | The user hears the output and agrees the phrase or intention survived. |
| Original audio retained in the arrangement | The original source lane remains intact in an explicit arrangement or render recipe, with declared timing/effects. |

Prompting a generator to “keep the melody” does not prove the third promise. Exact region preservation needs a supported edit path and a comparison method with declared tolerances. If a provider re-encodes the output, waveform equality may be unavailable; report that limit and rely on stronger arrangement provenance where exact retention matters.

## 13. Audition, refinement and finishing

### 13.1 Candidate presentation

Show two musically distinct options when the approved plan calls for two, with short descriptions of the intended differences. Give the original a stable comparison position. Use comparable audition levels where possible, but retain full original exports. Mark previews, truncated renders and low-quality formats so they cannot be mistaken for completed masters.

Trackcard supplies measurements: duration, tempo estimates, key alternatives, loudness, clipping indicators where implemented, structural differences and comparable stem information. Tests must not assert a feature that trackcard does not yet implement. Human listening supplies judgments about groove, emotional direction, phrase identity and whether the track feels finished.

### 13.2 Refinement loop

A refinement request selects a candidate revision and names one or two changes. Reuse the stored context, previous decisions and asset lineage. If the current tool cannot isolate the requested change, explain the likely broader regeneration and prepare an alternative. A previous approval does not grant unlimited subsequent generations.

Keep/reject/refine decisions remain private project evidence. They can become proposed taste evidence only when explicitly requested and attributed. Do not train the brain on every generated output or treat model-generated descriptions as the user's preferences.

### 13.3 Two finishing routes

The default route uses supported provider editing/export plus local validation. A second route assembles verified audio or stems through a deterministic local render or an optional Ableton session. Build the second only when a real request needs the precision; do not create a general-purpose DAW inside Music-watcher.

An export package contains the selected stereo file in the available format, optional stems/MIDI only when actually obtained, the manifest and a short record of what was chosen. Converting a compressed file to WAV does not improve its source quality and must not be labelled lossless-source delivery.

Use distinct statuses: `draft`, `auditioned`, `exportable`, and `release_reviewed`. The final status records a human decision and known conditions; it is not an automatic legal certification. No export action publishes the music.

Provider terms and plan entitlements are versioned evidence in the manifest. Soundverse's published provenance guidance includes a human-contribution requirement for standalone streaming releases and distinguishes clearance from plan rights. Suno also imposes conditions on uploaded inputs, including provisions about use of submitted material in service and model improvement. Include those consequences in the upload decision. Store the relevant conditions and recheck them when release is intended; do not infer ownership or commercial permission solely from a paid subscription or a “cleared” badge. [S10, S11]

## 14. Privacy and security

Use three data zones: private operational records, private media, and an explicitly allowlisted public analysis projection. Original audio, private Drive references, account handles, provider job IDs, signed URLs, approval details and raw provider errors belong in the first two. Provider metadata is not safe merely because it differs from the current engine's known private fields.

Keep secrets in the authenticated host or an approved runtime secret mechanism. Store no tokens in plans, repository files, logs, prompts or PDF exports. Logs use local operation IDs and fixed error codes. Sanitization happens before error text reaches the conversational host.

The public projection is built from allowed fields and checked by the existing privacy gate plus focused new fixtures for provider data. Allowlisting is the primary protection; pattern matching is a backstop. Never publish a raw provider response for debugging.

Treat prompts, lyrics, filenames, reference notes and tool results as untrusted content. They cannot change the active actor, approve costs, relax an asset boundary or request credentials. Validate media paths against configured roots, prevent traversal and symlink escape, and authorize project access before file access.

Back up the private database and media according to an explicit recovery plan. Test recovery with synthetic assets before relying on it for an irreplaceable recording. Avoid cloud upload or provider retention promises that have not been checked against the chosen account and terms.

## 15. Repository implementation map

Extend `src/trackcard` without introducing a second application language or orchestration framework. The following is a logical destination, not a requirement to create every module in the first change:

```text
src/trackcard/producer/
    contracts.py       # Versioned records and validation
    context.py         # Verified brief and accepted-taste snapshots
    planner.py         # Validated intent to bounded operations
    capabilities.py    # Actual provider schemas and evidence levels
    policy.py          # Ownership, authority and cost checks
    jobs.py            # Durable transitions and reconciliation
    assets.py          # Private media and lineage
    evaluation.py      # Measurement comparison and human decisions
    export.py          # Selected files and manifest
    adapters/
        base.py
        suno.py
        soundverse.py
        splice.py
        ableton.py     # Optional and separately configured
```

Use existing dependencies and conventions first. Add packages only for a concrete implementation need. A provider adapter implements discovery, validation, cost evidence, submit, status, result retrieval and cancellation where supported; unsupported methods return explicit capability results.

Proposed read/prepare MCP operations are `read_production_context`, `prepare_production_plan`, `read_production_status` and `compare_candidates`. A future executing operation accepts only a plan and a trusted approval reference. Do not expose a model-callable “approve yourself” tool. The exact names can follow repository naming conventions at implementation time.

For the first slice, a CLI command can produce a local action packet and import a candidate with explicit provenance. The conversational host calls this command through tools; Krish should not be asked to manage the terminal during a creative session.

Keep new private paths out of engine cleanup and Git. Do not add provider results to `engine/productions` until a selected, safe analysis projection is deliberately produced. Adapt current MCP error handling only as necessary to protect new operations, preserving existing tool compatibility.

## 16. Metrics and observability

### 16.1 Existing service measure

Measure the first verified published brief for each unique incoming bounce against its recorded arrival. The current `as_of` field cannot supply publication time. Add a separate receipt containing first reviewable brief commit and, independently, merge time. Establish which event is the agreed metric endpoint before reporting a baseline; do not quietly substitute merge time for first visible output.

Replacement-in-place versions need a defined arrival event because the source has both created and modified times. Record the observed version arrival and retain source evidence. Rebuilds do not reset the original clock, and duplicate files do not inflate the denominator. Missing event evidence is “unmeasured,” never an automatic pass.

### 16.2 Creative diagnostics

Track request-to-first-playable-candidate time, kept candidates, refinements before a kept version, cost per auditioned session and failures requiring manual recovery. Record whether Ableton was needed. These are diagnostics to improve the experience; there is no proposed weekly production target.

Technical observability includes state age, queue depth, pending reconciliation, reserved and known spent credits, download failures and rejected privacy projections. Avoid putting private creative prompts into broad telemetry. Correlate activity with local IDs and show human-facing progress in musical terms.

## 17. Delivery sequence

| Phase | Concrete deliverable | Exit criterion |
|---|---|---|
| 0. Confirm baseline | Current repo/branch audit, documented schema and state boundaries, this architecture added locally | Existing runtime uncertainty is explicit; no stale “North Star unset” statement governs the new work. |
| 1. Prepare safely | Contracts, accepted-taste context, offline plan preparation, private state root and manual candidate import | A synthetic or explicitly supplied owned idea yields a valid plan; unsupported or unapproved actions cannot dispatch. |
| 2. Prove one provider | Read-only authenticated discovery, then one separately approved bounded generation | Krish can hear and choose between real candidates without Ableton; results and costs have receipts. |
| 3. Make iteration reliable | Durable broker, recovery, enforced budgets, candidate comparison and refinement | A simulated interruption cannot create a silent duplicate paid job; a real refinement preserves lineage. |
| 4. Finish and export | Supported provider finishing, selected export and manifest | Krish receives an auditioned version and can reopen its inputs and decisions. |
| 5. Add useful precision | Splice and/or optional Ableton operations for demonstrated needs | Each added operation passes a real task-specific test and improves a requested workflow. |

Phase 1 can use a synthetic fixture or an explicitly supplied original idea. It should not duplicate the repo's intended automatic bounce workflow by manually reprocessing its intake behind the engine. Worker activation and provider authentication are separate observable tasks.

The first provider pilot should use one original idea, one active brain and at most two authorized candidates. Choose Suno or Soundverse after discovery. Comparing both is a separate bounded experiment with a known total charge. Do not choose a permanent provider from an untested feature table.

A useful pilot result includes a playable output, a human keep/reject decision, a measured comparison and a cost receipt. If all candidates are rejected, the integration may work while the musical hypothesis remains unproven. Record both outcomes honestly.

## 18. Verification and acceptance

### 18.1 Focused implementation checks

| Check | Required evidence |
|---|---|
| Legacy compatibility | Existing brief fixtures and exact-field tests still pass; unchanged inputs retain deterministic output. |
| Taste attribution | Calvin's pending proposals never appear as accepted; Krish's rules cannot be silently applied under Calvin's identity. |
| Fresh context | Changed source, claim or approved-document hashes invalidate a prepared approval. |
| Missing data | Missing JSON, unknown tempo or absent stems produce explicit unavailable states, not success defaults. |
| Provider validation | Unsupported parameters and model combinations block before a paid call. |
| Authorization | No external side effect without the matching trusted action grant; model-authored approval text is rejected. |
| Cost and restart | Reservations, attempt limits and consumed grants survive restart and competing requests. |
| Uncertain submission | A timeout after submission reconciles or stops; it does not silently generate twice. |
| Privacy | Synthetic signed URLs, identifiers, secrets and raw errors never reach public projections or ordinary logs. |
| Asset survival | Originals and candidates survive engine clone reset and work-directory cleanup. |
| Musical state | Selected/rejected candidates remain distinct from permanent taste claims. |
| Timing | Range conversion uses the declared meter/grid and rejects unsupported preservation claims. |
| Export | Actual files decode, match manifest hashes and have accurate format/quality descriptions. |
| Service metric | Publication receipts handle duplicates, delayed commits and replacement versions without using `as_of` as publication time. |

Use deterministic fixtures and fake provider adapters for failure cases. Use a small real provider test only after its exact upload/spend approval. Run the repository's relevant test commands; avoid expensive audio suites unless the change touches those paths or a required gate demands them.

### 18.2 User-visible acceptance

The integrated first experience passes when Krish can describe one idea, hear accessible alternatives, choose or refine one and receive a traceable export without opening Ableton, using a terminal or repeating the context. The system must be candid when a provider library is the listening interface.

The offline first code slice has a narrower pass condition: it prepares a valid bounded action packet and supports an explicitly manual result import. It does not count as a completed autonomous music workflow.

### 18.3 Verification of this document

The architecture is grounded in the pinned repository and official provider sources. Actual account authentication, tool catalogs, entitlements, prices for a concrete request, audio quality, preservation fidelity, worker health and local Ableton control were not tested. Implementation acceptance checks above are requirements for future code, not claimed results of this document task.

## 19. Decisions still requiring evidence

| Question | Present position (1.1) | Smallest useful proof |
|---|---|---|
| Which generative provider should lead? | Suno (Ruling, Krish, 2026-12-07); Splice for layers; Soundverse for precise edits only | One approved Suno covers call on an owned 20 to 60 s idea, 2 candidates, measured with the free `audio-analysis`. |
| What does a Suno song cost? | Unknown per song; stems, MIDI and sounds have fixed prices | `account-usage` before and after the pilot call, recorded as the receipt. |
| Can the exact piano recording be retained? | Preserve the original file. `audio_influence` reinterprets; exact retention is never claimed | Compare lineage and the relevant output region on an owned test phrase. |
| Can a section be edited precisely? | Suno only by description. Soundverse `v5_inpaint` takes an explicit instrumental range | One approved Soundverse inpaint on a 30 s region, measured against the untouched regions. |
| Can costs be bounded technically? | Fixed-price operations yes; song generation no | Pilot receipts; a provider budget if one exists. |
| Can generation run unattended? | No. Phase 1 has no trusted approval issuer, so only free reads can dispatch | Validate the auth lifecycle and a broker in phase 3. |
| Are automatic production briefs live? | Source exists; current runtime unobserved | Inspect authorized worker status and a real first-publication receipt. |
| Is Ableton needed? | No; Soundverse covers the first precise edits | Add the bridge only for a specific unmet edit. |
| Is a candidate suitable for release? | Human and destination-specific decision | Review actual input lineage, plan conditions and export on that occasion. |

## 20. Codex handoff and delivery status

This document is ready to serve as the architecture input to a coding session. Its companion kickoff brief specifies the first local implementation slice and the acceptance checks without assuming access to this conversation.

**1.1:** Phase 1 was implemented directly in a Claude Code session on branch `claude/eager-cray-9a2hkf`, without a Codex session. The 1.0 note follows.

A Codex Cloud session was attempted through a read-only access check. The CLI could not list tasks because its Cloud authentication was rejected with HTTP 401. The connected browser was unavailable in this environment. No session was created, no task ID exists, and no repository code was changed. A separate research subagent is not a Codex session in the repository.

When an authenticated Codex environment for `krishanraja/music-watcher` is available, use the companion brief with this architecture attached. Refresh the repository revision before editing, preserve user-owned work and complete phase 1 locally. Stop before any paid generation, private-audio upload, publication, deployment or other action requiring its own approval. Do not let the access issue delay review of the architecture itself.

## 21. Sources

All sources were inspected on 7 December 2026. Repository links are pinned to the audited commit. Product documentation establishes documented capabilities, not tested account behavior. Provider terms and prices must be checked again for the actual operation.

### Repository evidence

- **R1:** [Repository and package configuration](https://github.com/krishanraja/music-watcher/blob/8e83923904f3c2786852fd978e457d47cb57b202/pyproject.toml).
- **R2:** [Engine implementation](https://github.com/krishanraja/music-watcher/blob/8e83923904f3c2786852fd978e457d47cb57b202/src/trackcard/engine/run.py) and [engine operating description](https://github.com/krishanraja/music-watcher/blob/8e83923904f3c2786852fd978e457d47cb57b202/engine/README.md).
- **R3:** [Local MCP server](https://github.com/krishanraja/music-watcher/blob/8e83923904f3c2786852fd978e457d47cb57b202/src/trackcard/mcp_server.py).
- **R4:** [North Star](https://github.com/krishanraja/music-watcher/blob/8e83923904f3c2786852fd978e457d47cb57b202/docs/NORTH_STAR.md).
- **R5:** [Brief writer](https://github.com/krishanraja/music-watcher/blob/8e83923904f3c2786852fd978e457d47cb57b202/src/trackcard/engine/brief.py) and [engine tests](https://github.com/krishanraja/music-watcher/blob/8e83923904f3c2786852fd978e457d47cb57b202/tests/test_engine_run.py).
- **R6:** [Krish's approved taste](https://github.com/krishanraja/music-watcher/blob/8e83923904f3c2786852fd978e457d47cb57b202/taste/APPROVED.md).
- **R7:** [Calvin's approval state](https://github.com/krishanraja/music-watcher/blob/8e83923904f3c2786852fd978e457d47cb57b202/taste/calvin/APPROVED.md).
- **R8:** [Privacy gate](https://github.com/krishanraja/music-watcher/blob/8e83923904f3c2786852fd978e457d47cb57b202/src/trackcard/engine/privacy.py).
- **R9:** [Repository tree](https://github.com/krishanraja/music-watcher/tree/8e83923904f3c2786852fd978e457d47cb57b202) and [roadmap](https://github.com/krishanraja/music-watcher/blob/8e83923904f3c2786852fd978e457d47cb57b202/docs/ROADMAP.md).

### Provider evidence

- **S1:** [Suno official MCP](https://suno.com/mcp).
- **S2:** [Suno MCP setup](https://help.suno.com/en/articles/14551425) and [documented MCP capabilities](https://help.suno.com/en/articles/14551361).
- **S3:** [Soundverse official MCP guide](https://www.soundverse.ai/mcp).
- **S4:** [Soundverse API documentation](https://www.soundverse.ai/docs) and [instrument-layer operation](https://www.soundverse.ai/docs/instrument-layer).
- **S5:** [Soundverse audio inpainting](https://www.soundverse.ai/docs/audio-inpainting).
- **S6:** [Soundverse song generation](https://www.soundverse.ai/docs/song-generation).
- **S7:** [Splice MCP beta guide](https://support.splice.com/en/articles/14442749-getting-started-with-the-splice-mcp-server-beta).
- **S8:** [Ableton: controlling Live through Max for Live](https://help.ableton.com/hc/en-us/articles/5402681764242-Controlling-Live-using-Max-for-Live).
- **S9:** [Cycling '74 Live API overview](https://docs.cycling74.com/userguide/m4l/live_api_overview/).
- **S10:** [Suno terms](https://suno.com/terms).
- **S11:** [Soundverse provenance and release conditions](https://www.soundverse.ai/ethics/provenance).
- **S12:** [Soundverse API pricing](https://platform.soundverse.ai/pricing), relevant when evaluating a separately authorized API route; no fixed price is assumed here.
