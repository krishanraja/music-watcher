# The watcher (watch/)

New music from the artists Krish and Calvin already play. One list each, kept apart like the brains:
[`krish/RELEASES.md`](krish/RELEASES.md) and [`calvin/RELEASES.md`](calvin/RELEASES.md).

## What it does

1. **Builds the watchlist from the person's own playlist** (`taste/graph/tracks.csv`, `taste/calvin/graph/tracks.csv`):
   every artist first-named on a track, plus anyone who appears on two or more. Nothing else decides who is watched.
2. **Finds each artist on Deezer** by searching for one of their own playlist tracks, so a namesake is never watched
   by mistake. A match made by name alone is marked `name_only`; an artist not found is listed, never guessed. Matches
   are kept in `<who>/artists.json` and can be corrected by hand: set `id` to the right Deezer artist id, or to `null`
   to stop watching.
3. **Lists what they have released** in the last 45 days, newest first, with why each is there (how many of the
   artist's tracks are in the playlist, and the family). Weekly radio shows and DJ mixes go in their own section.

## Run it

```bash
trackcard watch releases --actor krish
```

It runs by itself every Friday (`.github/workflows/watch-releases.yml`) and commits only files under `watch/`. That
job installs nothing: `python -m trackcard.watch.releases` needs only Python.

## What it is and is not

- **Public data only.** The source is Deezer's public catalogue, with no key and no account. Nothing here reads
  Drive, a bounce or anyone's listening.
- **Not taste.** A release on this list says nothing about whether they like it. When Krish or Calvin says something
  about one, their words go in `taste/brain/evidence.jsonl` as always (`AGENTS.md`, "The Music Brain"), and only then
  count.
- **Main-artist releases only.** A remix the artist made for someone else's release is not listed.
- **Gigs are not here yet.** The sources that cover club nights need either a key or a decision about an unofficial
  route, and a list of gigs near someone says where they live, which a public repository should not. Both are Krish's
  call.
