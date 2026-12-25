"""New releases from the artists in one person's playlist.

The watchlist is that person's own playlist graph (taste/graph/tracks.csv or taste/calvin/graph/tracks.csv): every
artist who is first-named on a track, plus anyone who appears on two or more. Nothing else decides who is watched.

The source is Deezer's public API (no key, no account). An artist is matched by searching for one of their own
playlist tracks, so "Lane 8" is the Lane 8 who made the track in the playlist, never a namesake; an artist found only
by name is marked `name_only`, and an artist not found is listed, never guessed. Matches are kept in
watch/<who>/artists.json so they are made once and can be corrected by hand.

Each run writes watch/<who>/releases.json (every release seen, with the day it was first seen) and RELEASES.md (the
last weeks, newest first, with why each is there). All of it is public data about public releases; the repository's
privacy rules still hold, and nothing here reads Drive, a bounce or an account.

What the person says about a release is taste evidence and goes where their words always go
(taste/brain/evidence.jsonl, AGENTS.md). This module never writes there, and never proposes a rule.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.deezer.com"
USER_AGENT = "music-watcher (personal use)"
BRAINS = {"krish": Path("taste"), "calvin": Path("taste/calvin")}
OUT = Path("watch")
WINDOW_DAYS = 45
RESOLVE_PER_RUN = 400
PAGE = 100


class WatchError(Exception):
    pass


def norm(s: str) -> str:
    """Lowercase, accents and punctuation folded, for comparing names."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def base_title(title: str) -> str:
    """A track's title without its mix or feature suffix: 'Need You - Radio Edit' -> 'Need You'."""
    t = re.split(r"\s+[-–]\s+|\s*[(\[]", title or "", maxsplit=1)[0]
    return t.strip() or (title or "").strip()


def same_artist(a: str, b: str) -> bool:
    """Two normalised names for one act: equal, or one is the other plus whole words."""
    if not a or not b:
        return False
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    return len(short) >= 4 and (long_.startswith(short + " ") or long_.endswith(" " + short))


MIX = re.compile(r"\(dj mix\)|\[mixed\]|continuous mix|\bradio show\b", re.I)


def watchlist(repo: Path, who: str) -> list[dict]:
    if who not in BRAINS:
        raise WatchError("actor_unknown")
    p = repo / BRAINS[who] / "graph" / "tracks.csv"
    if not p.exists():
        raise WatchError("playlist_unavailable")
    seen: dict[str, dict] = {}
    with p.open(newline="") as f:
        for r in csv.DictReader(f):
            names = [a.strip() for a in (r.get("artists") or "").split(";") if a.strip()]
            for i, name in enumerate(names):
                a = seen.setdefault(norm(name), {"name": name, "tracks": 0, "primary": 0, "titles": [],
                                                 "families": {}, "last_added": ""})
                a["tracks"] += 1
                a["primary"] += i == 0
                if i == 0 and r.get("title"):
                    a["titles"].append(r["title"])
                fam = r.get("primary_family") or ""
                if fam:
                    a["families"][fam] = a["families"].get(fam, 0) + 1
                a["last_added"] = max(a["last_added"], (r.get("added_at") or "")[:10])
    out = []
    for key, a in seen.items():
        if not (a["primary"] or a["tracks"] >= 2):
            continue
        fam = max(a["families"], key=a["families"].get) if a["families"] else None
        out.append({"key": key, "name": a["name"], "tracks": a["tracks"], "family": fam,
                    "last_added": a["last_added"], "titles": a["titles"][:3]})
    return sorted(out, key=lambda a: (-a["tracks"], a["key"]))


# ---------------------------------------------------------------- Deezer

class Deezer:
    """`fetch(url) -> dict` can be swapped for tests. Stays under Deezer's 50 requests per 5 seconds."""

    def __init__(self, fetch=None, pause: float = 0.12):
        self._fetch, self.pause, self.calls = fetch or self._http, pause, 0

    def _http(self, url: str) -> dict:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    data = json.loads(r.read().decode("utf-8"))
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
                data = {"error": {"code": -1}}
            err = (data.get("error") or {}).get("code") if isinstance(data, dict) else -1
            if err in (4, -1) and attempt < 2:  # 4: quota; -1: network. Wait and try again.
                time.sleep(2 + 3 * attempt)
                continue
            return data
        return data

    def get(self, path: str, **params) -> dict:
        self.calls += 1
        if self.pause:
            time.sleep(self.pause)
        url = f"{API}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
        data = self._fetch(url)
        if not isinstance(data, dict):
            raise WatchError("source_unreadable")
        if data.get("error"):
            code = data["error"].get("code")
            if code == 800:  # no data
                return {"data": []}
            raise WatchError("source_quota" if code == 4 else "source_unavailable")
        return data

    def resolve(self, artist: dict) -> dict | None:
        """{"id", "name", "how"} for a watchlist artist, or None. A track match beats a name match.

        A track match needs the same title and a name that is the same or contains the other ("RÜFÜS DU SOL" is
        "RÜFÜS" on older releases). The strict query misses tracks with a guest, so a plain one follows it."""
        want = norm(artist["name"])
        for title in artist.get("titles") or []:
            base = base_title(title)
            for q in (f'artist:"{artist["name"]}" track:"{base}"', f'{artist["name"]} {base}'):
                for t in self.get("/search", q=q, limit=8).get("data", []):
                    a = t.get("artist") or {}
                    if norm(base_title(t.get("title", ""))) == norm(base) and same_artist(want, norm(a.get("name", ""))):
                        return {"id": a["id"], "name": a["name"], "how": "track"}
        hits = [a for a in self.get("/search/artist", q=artist["name"], limit=5).get("data", [])
                if norm(a.get("name", "")) == want]
        if hits:
            best = max(hits, key=lambda a: a.get("nb_fan") or 0)
            return {"id": best["id"], "name": best["name"], "how": "name_only"}
        return None

    def releases(self, artist_id: int, since: str) -> list[dict]:
        out, index = [], 0
        while True:
            page = self.get(f"/artist/{artist_id}/albums", limit=PAGE, index=index)
            rows = page.get("data", [])
            for a in rows:
                d = a.get("release_date") or ""
                if d >= since:
                    out.append({"id": a["id"], "title": a.get("title", ""), "date": d,
                                "type": a.get("record_type") or "release", "link": a.get("link", "")})
            if not page.get("next") or len(rows) < PAGE or index >= 400:
                return out
            index += PAGE


# ---------------------------------------------------------------- a run

def _load(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _dump(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def run(repo: Path, who: str, *, source: Deezer | None = None, today: str | None = None,
        window_days: int = WINDOW_DAYS, limit: int | None = None) -> dict:
    """Resolve new artists, fetch releases since the window opened, write the three files. Returns a summary."""
    source = source or Deezer()
    today = today or dt.date.today().isoformat()
    since = (dt.date.fromisoformat(today) - dt.timedelta(days=window_days)).isoformat()
    out = repo / OUT / who
    artists = watchlist(repo, who)[:limit]
    amap = _load(out / "artists.json", {})
    state = _load(out / "releases.json", {"releases": {}})
    resolved = 0
    for a in artists:
        if a["key"] in amap or resolved >= RESOLVE_PER_RUN:
            continue
        hit = source.resolve(a)
        amap[a["key"]] = {"name": a["name"], **(hit or {"id": None, "how": "not_found"}), "checked": today}
        resolved += 1
    new, failed = [], 0
    for a in artists:
        m = amap.get(a["key"]) or {}
        if not m.get("id"):
            continue
        try:
            rels = source.releases(m["id"], since)
        except WatchError:
            failed += 1
            continue
        for r in rels:
            if r["date"] > today:  # announced, not out yet: keep it for the day it lands
                continue
            key = str(r["id"])
            row = state["releases"].get(key)
            if row is None:
                row = state["releases"][key] = {**r, "artists": [], "first_seen": today}
                new.append(key)
            if a["name"] not in row["artists"]:
                row["artists"].append(a["name"])
    state["as_of"], state["window_days"], state["source"] = today, window_days, "Deezer public API"
    _dump(out / "artists.json", amap)
    _dump(out / "releases.json", state)
    by_key = {a["key"]: a for a in artists}
    fresh = {k for k, r in state["releases"].items() if r["first_seen"] == today}  # stays true on a same-day rerun
    (out / "RELEASES.md").write_text(render(who, state, by_key, amap, since, today, fresh), encoding="utf-8")
    return {"who": who, "watched": len(artists), "matched": sum(1 for a in artists if (amap.get(a["key"]) or {}).get("id")),
            "not_found": sum(1 for a in artists if (amap.get(a["key"]) or {}).get("how") == "not_found"),
            "new": len(new), "in_window": sum(1 for r in state["releases"].values() if r["date"] >= since),
            "failed_artists": failed, "calls": source.calls}


FAMILY_WORDS = {"german_melodic_deep": "German melodic deep", "sunny_vocal_deep": "sunny vocal deep",
                "uk_soulful_club": "UK soulful club", "global_downtempo": "global downtempo",
                "melodic_progressive": "melodic progressive", "organic_afro_house": "organic and afro house",
                "future_bass_indie_electronic": "future bass and indie electronic",
                "groove_tech_house": "groove tech house"}


def render(who: str, state: dict, by_key: dict, amap: dict, since: str, today: str, new: set[str]) -> str:
    name = who.capitalize()
    def weight(r):
        return max((by_key[norm(a)]["tracks"] for a in r["artists"] if norm(a) in by_key), default=0)
    rows = sorted((r for r in state["releases"].values() if r["date"] >= since),
                  key=lambda r: (r["date"], weight(r), r["title"]), reverse=True)
    lines = [f"# New music for {name}", "",
             f"Releases since {since} from the artists in {name}'s playlist, newest first. Written by "
             f"`trackcard watch releases --actor {who}` on {today}; do not edit by hand.", "",
             "Source: Deezer's public catalogue, read from the release's own page. \"In the playlist\" counts are "
             "measured from the playlist graph. The family is Claude's read of the artist, not a measurement.", ""]
    mixes = [r for r in rows if MIX.search(r["title"])]
    rows = [r for r in rows if not MIX.search(r["title"])]
    if not rows:
        lines += ["Nothing new in this window.", ""]
    for r in rows:
        why = []
        for artist in r["artists"]:
            a = by_key.get(norm(artist))
            if a:
                fam = FAMILY_WORDS.get(a["family"] or "", (a["family"] or "").replace("_", " "))
                why.append(f"{a['tracks']} track{'s' if a['tracks'] != 1 else ''} by {artist} in the playlist"
                           + (f", {fam}" if fam else ""))
        flag = " **new**" if str(r["id"]) in new else ""
        lines.append(f"- {r['date']}{flag} · **{', '.join(r['artists'])}** · [{r['title']}]({r['link']}) "
                     f"({r['type']}) · {'; '.join(why)}")
    if mixes:
        lines += ["", "## Radio shows and DJ mixes", ""]
        lines += [f"- {r['date']} · {', '.join(r['artists'])} · [{r['title']}]({r['link']})" for r in mixes]
    name_only = sorted(m["name"] for m in amap.values() if m.get("how") == "name_only")
    missing = sorted(m["name"] for m in amap.values() if m.get("how") == "not_found")
    lines += ["", "## How to use this", "",
              f"- Heard one? Tell a session what {name} thinks of it, in their words. That goes in the evidence log "
              "and counts toward their taste; this list never does on its own.",
              "- A release here is by the main artist. A remix they made for someone else's release is not listed.",
              "- Deezer files acts that share a name on one page, so a short or common name can bring in a "
              "namesake's release.",
              f"- Matched by name only, so check before trusting ({len(name_only)}): "
              + (", ".join(name_only) if name_only else "none") + ".",
              f"- Not found on Deezer, so not watched ({len(missing)}): " + (", ".join(missing) if missing else "none")
              + ".", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """`python -m trackcard.watch.releases --actor krish`: the same run without installing trackcard's audio stack."""
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--actor", choices=sorted(BRAINS), required=True)
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    ap.add_argument("--days", type=int, default=WINDOW_DAYS)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args(argv)
    try:
        print(json.dumps(run(a.repo.resolve(), a.actor, window_days=a.days, limit=a.limit), indent=2))
    except WatchError as e:
        print(f"error: {e}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
