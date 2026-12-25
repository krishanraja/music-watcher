# How good is the key reading?

Measured on 25 December 2026 against the GiantSteps Key dataset: 604 two-minute previews of electronic dance music,
each with a key label from experts (Knees et al., ISMIR 2015). Its biggest genres are progressive house, tech house and
deep house. The numbers below are recorded in [`key-benchmark.json`](key-benchmark.json), and a test fails if this page
quotes anything else.

## The result

The dataset was split in two by a hash of each track's id. The **dev** half was used to choose the method. The
**test** half was read once, after the method was fixed, with the real `analyze_key` on the real audio.

| Half | Tracks | Right key first, before | Right key first, now | With part credit, before | With part credit, now |
|---|---|---|---|---|---|
| dev (used for choosing) | 295 | 42.7% | 63.1% | 52.7% | 71.4% |
| **test (never used for choosing)** | 309 | 46.3% | **59.2%** | 55.0% | **67.6%** |

"Part credit" is the MIREX score: a key a fifth away counts 0.5, the relative major or minor 0.3, the same tonic in
the other mode 0.2.

What that means for a card, on the test half:

- **The first key is right about 6 times in 10**, up from under 5.
- **"Confidence high" means right about 3 times in 4** (73%, on 184 of 309 tracks). Medium is 40%, low 35%. Before, high
  meant 57%.
- **"Also likely" is shown on 38% of tracks**, down from 80%. Counting it, the right key is on the card for 67%.
- **What is still wrong:** 11% are a fifth away, 6% the relative key, 6% the other mode, and 18% something else.
- **Major tracks are the weak spot.** One track in six is major, and the right key comes first on 35% of them. The card
  answers "major" about as often as major is true (19% against 17%).

## What changed (trackcard 0.5.0)

1. **A sharper pitch profile.** The harmonic part is read with a constant-Q spectrum at three bins a semitone, centred
   on the notes after estimating the track's tuning, log-compressed, with each moment normalised. On the dev half
   this alone took the right-key-first rate from 43% to 58%.
2. **A key profile made from electronic music** ("bgate", Faraldo, Jordà and Herrera 2017, as published in Essentia),
   in place of the Krumhansl-Kessler profiles, which come from listening tests on classical harmony.
3. **A small lean to minor** (0.08 on every minor key's score), set so the share of "major" answers matches the share
   of major tracks. A larger lean scored slightly higher on dev and found fewer of the major tracks, so it was not
   taken.
4. **"Also likely" means something.** It names the best closely related key (a fifth away, relative, or the other
   mode) when it scores within 0.12, judged so that the lean to minor can never make a clear major look like a tie.

Tried on dev and not taken: adding the bass register's strongest note (no gain), spectral whitening with peak picking
(about the same, more moving parts), and a profile that never answers major (higher on this dataset, and wrong for
every major track).

## What this does not tell you

- **It is not Krish's or Calvin's music.** These are Beatport previews from 2015 and earlier. The makers' own bounces
  are the real test: the quality manual's bar is the right key first on 16 of 20 of them
  ([`QUALITY_MANUAL.md`](QUALITY_MANUAL.md), "Tempo and key"). The one real case on record, a D minor riff that leans on
  G and A, is kept as a test: the card answers G minor and names D minor as also likely.
- **A preview is two minutes.** A full bounce has more harmony to read, which usually helps.
- **Cards measured before 0.5.0 keep their old key.** The playlist graphs and the cards in `taste/` were measured with
  the earlier method. Their `trackcard_version` says which.

## Run it again

```bash
python tools/key_benchmark.py fetch --cache ~/.cache/music-watcher/giantsteps
```

```bash
python tools/key_benchmark.py run --cache ~/.cache/music-watcher/giantsteps --split dev
```

The fetch is about 850 MB and the cache must be outside the repository. A run takes about 10 minutes on four cores.
**Choose on dev.** Read `--split test` only to report a method already chosen, then update
[`key-benchmark.json`](key-benchmark.json) and this page together.
