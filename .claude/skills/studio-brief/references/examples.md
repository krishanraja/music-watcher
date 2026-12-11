# Two worked briefs

Both are illustrative conversations. The numbers come from real reads:
- **Example 1:** the test fixture's project "sunrise" (126 BPM, G minor, with a close alternative of D# major) and
  Krish's accepted rules.
- **Example 2:** a real `--find` on his playlist.

A test (`tests/test_studio_brief.py`) plans every intent below, so these examples stay true.

## 1. A growling bass loop for a track he's making (2 questions)

> **Claude:** What's the spark? Say it any way: a feeling, a scene, a track it should sit next to, a sound in your
> head. Or tap one. *[A bass loop for Sunrise · A German melodic deep song sketch · Surprise me]*
>
> **Krish:** something growly for the drop in sunrise but it can't fight the pads
>
> **Claude:** A growl that knows its place, love it. Here's what I heard:
> ```
> Kind ........ loop (bass) ✓
> For ......... Sunrise: 126 BPM, key uncertain (G minor or D# major) ✓
> What ........ "something growly for the drop" ✓  "can't fight the pads" ✓
> Comes out ... ?
> Style ....... your growling bass rule ✓
> Inspired by . (skip)
> ```
> Rolling or punchy? *[Rolling: hypnotic, held energy · Punchy: crisp, driving · Surprise me]*
>
> **Krish:** rolling
>
> **Claude:** Sunrise's key reading is torn between G minor and D# major. Which does the drop sit in? *[G minor ·
> D# major · Leave it free]*
>
> **Krish:** G minor
>
> **Claude:** *(plans, then shows the card)*
> ```
> Your words: "something growly for the drop in sunrise but it can't fight the pads"
> Making: a loop, 2 takes, for Sunrise (126 BPM, G minor)
> Asking Suno for: "growling reese bass loop, rolling and hypnotic, gritty but restrained, leaves room for lush
>                   pads, mono low end, for a melodic deep house drop"
> Cost: 2 Suno credits (fixed)
> Change any line, or go.
> ```
> **Krish:** go
>
> **Claude:** Run T10 on your Suno account: one sounds-create call (2 takes), at most 2 credits?

```json intent
{"actor": "krish", "project": "sunrise", "intent_kind": "create_sound",
 "words": "something growly for the drop in sunrise but it can't fight the pads",
 "brief": {"kind": "loop", "what": "growly bass for the drop", "purpose": "this_track",
           "outcome": "rolling; can't fight the pads", "style": "his growling bass rule",
           "rules_on": ["sound_design.growl_bass"]},
 "treatments": [{"label": "A", "loop": true, "key": "Gm",
                 "description": "growling reese bass loop, rolling and hypnotic, gritty but restrained, leaves room for lush pads, mono low end, for a melodic deep house drop"}]}
```

## 2. A sunrise song sketch "like that Lane 8 one" (3 questions)

> **Krish:** I want something that feels like the end of a night when the sun's coming up, kind of like that lane 8
> track with the really long intro
>
> **Claude:** *(runs `--find "lane 8"`: "And We Knew It Was Our Time", measured at 124 BPM, D# minor, with a 64-bar
> intro, in his melodic progressive family)* The sun coming up after a long night, with patience before it lands.
> Here's what I heard:
> ```
> Kind ........ ?
> For ......... a new idea ✓
> What ........ "the end of a night when the sun's coming up" ✓
> Comes out ... slow build ✓ (the long intro)
> Style ....... melodic progressive (from the Lane 8 track) ✓
> Inspired by . And We Knew It Was Our Time: measured 124 BPM, D# minor, 64-bar intro ✓
> ```
> What are we making? *[A song sketch · A loop to start from · Find samples on Splice (free) · Surprise me]*
>
> **Krish:** song sketch
>
> **Claude:** Instrumental, vocal chops, or a sung vocal? *[Instrumental · Vocal chops · A sung vocal]*
>
> **Krish:** instrumental
>
> **Claude:** Lean on your panning and stereo detail? *[Yes · Not this time]*
>
> **Krish:** yes
>
> **Claude:** Two directions: Close stays on your words, Brave takes them somewhere new. *(shows the card with both
> style strings and a 90 s length; cost unknown until T2; then the approval line naming T2 or T5 and a credit cap)*

```json intent
{"actor": "krish", "intent_kind": "create_song", "instrumental": true,
 "words": "I want something that feels like the end of a night when the sun's coming up, kind of like that lane 8 track with the really long intro",
 "brief": {"kind": "song", "what": "the end of a night when the sun's coming up", "purpose": "new_idea",
           "outcome": "slow build, instrumental", "style": "melodic progressive",
           "inspiration": ["measured: 124 BPM, D# minor, 64-bar intro, melodic progressive"],
           "rules_on": ["mix.stereo_movement"]},
 "treatments": [
   {"label": "Close", "title": "First Light",
    "style": "melodic progressive house, 124 BPM, D# minor, long patient intro, rolling bassline, arpeggiated synth lead, lush chords, euphoric sunrise, emotive, wide stereo panning, airy highs",
    "negative_style": "vocals, cheesy, big room", "duration": 90, "variety": 1, "weirdness": 0.25, "style_influence": 0.8},
   {"label": "Brave", "title": "First Light",
    "style": "melodic progressive house, 124 BPM, D# minor, long patient intro, rolling bassline, arpeggiated synth lead, lush chords, euphoric sunrise, emotive, wide stereo panning, airy highs",
    "negative_style": "vocals, cheesy, big room", "duration": 90, "variety": 3, "weirdness": 0.6, "style_influence": 0.5}]}
```

The style string carries the measured traits (124 BPM, D# minor, the long intro), never "Lane 8".
