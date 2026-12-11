# The question bank

Ask only for a slot his words left empty, one question per message. Every option comes from
`trackcard produce menu --actor <who> [--project <slug>]`. Put his default first. **Surprise me** is always one of
the options, and his own words always beat any option.

## Kind (`menu.kinds`)

> What are we making?

| Option | Route | Cost |
|---|---|---|
| A song sketch | Suno `audio-create`, intent `create_song` | unknown until T2 |
| A loop | Suno `sounds-create` with `loop: true`, intent `create_sound` | 2 credits, 2 takes |
| A one-shot or effect | Suno `sounds-create`, intent `create_sound` | 2 credits, 2 takes |
| Find a sample on Splice | Splice `describe_a_sound`, intent `find_layer` | free |

If he said "a sound", ask loop or one-shot only. If he said "drums for my track", Splice search comes first, because
it is free.

## For (`menu.purposes`)

> Is it for something you're making?

- **For [project title]**, when the menu has a project: tempo, key and gaps come with it. For a loop the tempo is set
  from the brief, and the key unless the brief's key reading was uncertain.
- **A new idea:** tempo and key come from the style.
- **A reference to steer me:** short, and never meant for the track itself.

## Style (`menu.families`)

> Which corner of your taste? *(your playlist's biggest families)*

The top three families by playlist share, each with its measured tempo in small print, plus **Like a track I'll
name**, which then runs `--find`. Calvin's families come from his own graph.

## How it comes out (`menu.feel`, `menu.directions`)

Ask about one or two axes only, the ones that matter for this kind:

| Kind | Axes worth asking |
|---|---|
| Loop | energy (rolling or punchy), space (warm and close, or wide and airy) |
| One-shot or effect | space, and one plain question about length (a hit or a tail) |
| Song | time of night (late night or sunrise), journey (straight in or slow build), voice |
| Splice | none; his words go straight into the query |

> Rolling or punchy? *(rolling: hypnotic, held energy · punchy: crisp drums, driving)*

For a song, also ask the length: **a sketch** (60 to 90 s) or **longer** (up to 3 min).

## His rules (`menu.rules`)

> Lean on your growling bass, chopped vocals and panning?

- **All of them**
- **Just [the one that fits this kind]**
- **Not this time**

The tags come from each rule's `tags`. Only this person's accepted rules ever appear. Record the claim ids he kept in
the brief's `rules_on`; the planner refuses any id that is not one of his accepted rules.

## Inspiration

> Anything it should sit next to? A track, a scene, a moment?

- A track or artist: `--find` gives measured traits, the only form a generator ever gets.
- A scene ("2am on the drive home"): becomes mood tags; say how you read it.
- **Skip.**
