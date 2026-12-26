# Request craft: from a brief to the fields a provider reads

The limits and conflicts below match the live schemas, read 2026-12-07. The planner (`src/trackcard/producer/planner.py`)
refuses anything outside them with a fixed code. Fix the request quietly and plan again; he never sees the code.

## A song sketch: Suno `audio-create`, intent `create_song`

**Custom mode** (preferred: it gives you control):
- `style`, `instrumental`, `title`, optionally `negative_style`, `duration`, and the controls.
- `lyrics` only when he gives them. A sung song with no lyrics is better asked as a description instead (simple mode).

**Simple mode:** `description` alone. Use it when he wants a sung song and has no words for it.

**The style string,** 8 to 15 tags, in this order:
1. The family or genre, in plain genre words: "melodic progressive house", "deep house".
2. Tempo and key: "124 BPM, D# minor", from the project or a `--find` match.
3. The core sound: bass, drums, lead or chords: "rolling bassline, crisp drums, arpeggiated synth lead".
4. Mood, from the feel pairs: "euphoric, sunrise".
5. Production and mix, from the feel pairs and the rule tags he kept: "wide stereo panning, airy highs".

Write it in his kind of words, not generic ones. "Patient, emotive" beats "good".

**The other fields:**
- `negative_style`: what he says he does not want ("no vocals", "not cheesy"), as tags: "cheesy, pop vocal". It needs
  a `style`.
- `instrumental`: `true` unless he wants a voice. Vocal chops on an instrumental are a style tag ("chopped vocal
  samples"); whether Suno keeps chops when `instrumental` is true is unproven (my read), so say so the first time.
- `duration` (15 to 360 s): a sketch is 60 to 90 s. Leave it out for a full song.
- `title`: a short name from his words; it is how he finds the take in his library.

**Controls** (`variety` 0 to 4 whole; `weirdness` and `style_influence` 0 to 1), from `menu.directions`:

| Direction | variety | weirdness | style_influence |
|---|---|---|---|
| Close | 1 | 0.25 | 0.8 |
| Brave | 3 | 0.6 | 0.5 |

Controls and `negative_style` need the advanced-controls grant on his plan. It was granted when read on 2026-12-07.

**Refused** (code `request_conflict`):
- `description` together with `style`, `negative_style`, or lyrics on a sung song;
- `negative_style` without `style`;
- `lyrics` with `instrumental: true`;
- any sound field (`loop`, `tempo`, `key`) on a song.

```json intent
{"actor": "krish", "intent_kind": "create_song", "instrumental": true,
 "words": "<his words, whole>",
 "brief": {"kind": "song", "what": "...", "purpose": "new_idea", "outcome": "...", "style": "...",
           "inspiration": ["..."], "rules_on": ["mix.stereo_movement"]},
 "treatments": [
   {"label": "Close", "style": "...", "negative_style": "...", "title": "...", "duration": 90,
    "variety": 1, "weirdness": 0.25, "style_influence": 0.8},
   {"label": "Brave", "style": "...", "negative_style": "...", "title": "...", "duration": 90,
    "variety": 3, "weirdness": 0.6, "style_influence": 0.5}]}
```

## A song grown from takes he kept: Suno `audio-create` with references, intent `create_song`

Use this when he wants a track built from one or two takes he already kept (trial T11). The takes must still be in
his Suno library, and their private candidate records must hold the provider's handle (`trackcard produce import
--provider-handle`), which never leaves the private state folder.

- **Simple mode only:** a `description`, and no `style`, `negative_style`, `lyrics`, `variety` or `style_influence`.
  The planner refuses those with references (`request_conflict`).
- **The description** says what to do with the takes, in his own words where he gave them: which one opens, which one
  lifts, the tempo and key to hold, and what the rest of the arrangement should be. Name a take by its title only if
  the titles differ; otherwise tell them apart by how they sound ("the heavier loop", "the brighter loop"). Never an
  id or a link.
- `instrumental`, `title`, `duration` and `weirdness` are allowed.
- **Cost:** unknown until T11 has a receipt. One call makes 2 songs. Say plainly that the price cannot be capped in
  advance, and ask him for the most he accepts.

```json intent
{"actor": "krish", "intent_kind": "create_song", "instrumental": true,
 "words": "<his words, whole>",
 "target_candidate_ids": ["cand-0000000000000000", "cand-1111111111111111"],
 "brief": {"kind": "song", "what": "...", "purpose": "new_idea", "outcome": "...", "inspiration": ["..."]},
 "treatments": [{"label": "A", "title": "...", "duration": 120, "description": "..."}]}
```

## A loop, one-shot or effect: Suno `sounds-create`, intent `create_sound`

**The description** (at most 500 characters), in three parts:
1. **What it is:** "growling reese bass loop", "short vinyl crackle riser", "dry rim shot".
2. **Its character, from his feel words:** "gritty but restrained", "warm and close".
3. **Where it sits:** "sits under lush pads", "for a melodic deep house groove". This guides the timbre, but don't
   overload it.

**The other fields:**
- `loop: true` for a loop.
- `tempo` (whole BPM) and `key` (Suno's list: "C" to "B", "Cm" to "Bm"). For his track, the planner fills both from the
  brief. It leaves the key out when the brief's key reading had a close alternative; then ask him the key or leave it
  free.
- `title`: optional.

One call always returns two takes, at 2 credits fixed.

**Refused** (`request_conflict`): any song field (`style`, `lyrics`, `variety` and so on) on a sound.

```json intent
{"actor": "krish", "project": "<slug, when it is for his track>", "intent_kind": "create_sound",
 "words": "<his words, whole>",
 "brief": {"kind": "loop", "what": "...", "purpose": "this_track", "outcome": "...", "rules_on": []},
 "treatments": [{"label": "A", "description": "...", "loop": true}]}
```

## A sample: Splice `describe_a_sound`, intent `find_layer` (free)

- **His words, nearly as he said them,** plus key and tempo when it is for his track, and "loop" or "one-shot". Splice
  reads tempo, key, exclusions and artist references from the query.
- **A gap from his track's brief:** use `gap_index`. Its search arguments were already measured by the engine.

```json intent
{"actor": "krish", "intent_kind": "find_layer", "query": "warm afro percussion loop 122 bpm, no vocals",
 "words": "<his words, whole>", "treatments": []}
```

## Always

- **His words go whole in `words`.** The brief's slots keep his phrases too.
- **No links, ids, emails or file paths anywhere in the intent.** The planner refuses them in the brief.
- **Artist and track names never reach Suno's fields.** Send the measured traits from `--find`.
