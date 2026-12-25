"""The release watcher (src/trackcard/watch/releases.py) against a scripted Deezer. No network."""
import json
import re
import urllib.parse
from pathlib import Path

import pytest
from click.testing import CliRunner

from trackcard.cli import main
from trackcard.watch import releases as rel

REPO = Path(__file__).resolve().parents[1]

PLAYLIST = """artists,id,title,added_at,primary_family
Lane 8; Massane,t1,And We Knew It Was Our Time,2024-01-05T10:00:00Z,melodic_progressive
Lane 8,t2,Brightest Lights - Edit,2025-03-01T10:00:00Z,melodic_progressive
RÜFÜS DU SOL,t3,Innerbloom,2019-02-02T10:00:00Z,uk_soulful_club
Flight Facilities; NÏKA,t4,Need You,2018-08-09T02:40:22Z,uk_soulful_club
Some Guest; Nobody Known,t5,Obscure Tune (Dub),2020-01-01T10:00:00Z,global_downtempo
Twin Name,t6,Shared Title,2021-01-01T10:00:00Z,groove_tech_house
"""


class FakeDeezer:
    """Answers the three endpoints the watcher uses, from small tables. Counts every call."""

    def __init__(self):
        self.tracks = [  # (title, artist id, artist name as Deezer spells it)
            ("And We Knew It Was Our Time", 11, "Lane 8"), ("Innerbloom", 22, "RÜFÜS"),
            ("Innerbloom", 99, "Rufus Wainwright Tribute"), ("Need You", 33, "Flight Facilities")]
        self.artists = [(44, "Twin Name", 10), (45, "Twin Name", 9000), (46, "Twin Names", 99999)]
        self.albums = {11: [(1, "New Single", "2026-12-20", "single"), (2, "Old Album", "2024-01-01", "album"),
                            (3, "Group Therapy 700 (DJ Mix)", "2026-12-18", "album"),
                            (4, "Out Next Month", "2027-01-20", "single")],
                       22: [(5, "Innerbloom XI", "2026-12-01", "single")], 33: [], 45: [(6, "Twin Thing", "2026-12-10", "ep")]}
        self.urls = []
        self.fail = set()

    def fetch(self, url):
        self.urls.append(url)
        u = urllib.parse.urlparse(url)
        q = urllib.parse.parse_qs(u.query)
        if u.path == "/search":
            text = q["q"][0]
            strict = re.match(r'artist:"(.*)" track:"(.*)"', text)
            rows = [t for t in self.tracks if (strict and t[0] == strict.group(2) and strict.group(1) == t[2])
                    or (not strict and t[0] in text)]
            return {"data": [{"title": t[0], "artist": {"id": t[1], "name": t[2]}} for t in rows]}
        if u.path == "/search/artist":
            return {"data": [{"id": i, "name": n, "nb_fan": f} for i, n, f in self.artists if n.lower() in q["q"][0].lower()
                             or q["q"][0].lower() in n.lower()]}
        m = re.match(r"/artist/(\d+)/albums", u.path)
        aid = int(m.group(1))
        if aid in self.fail:
            return {"error": {"code": 4}}
        return {"data": [{"id": i, "title": t, "release_date": d, "record_type": k,
                          "link": f"https://www.deezer.com/album/{i}"} for i, t, d, k in self.albums.get(aid, [])]}


@pytest.fixture
def repo(tmp_path):
    g = tmp_path / "taste" / "graph"
    g.mkdir(parents=True)
    (g / "tracks.csv").write_text(PLAYLIST, encoding="utf-8")
    return tmp_path


def go(repo, fake, **kw):
    return rel.run(repo, "krish", source=rel.Deezer(fetch=fake.fetch, pause=0), today="2026-12-25", **kw)


def test_the_watchlist_is_the_persons_own_playlist(repo):
    wl = rel.watchlist(repo, "krish")
    names = [a["name"] for a in wl]
    assert names[0] == "Lane 8" and wl[0]["tracks"] == 2 and wl[0]["family"] == "melodic_progressive"
    assert "Massane" not in names and "NÏKA" not in names  # a one-off guest is not watched
    assert "Some Guest" in names and "Nobody Known" not in names
    with pytest.raises(rel.WatchError):
        rel.watchlist(repo, "calvin")  # Calvin's list comes only from Calvin's graph
    with pytest.raises(rel.WatchError):
        rel.watchlist(repo, "someone")
    real = rel.watchlist(REPO, "krish")
    assert len(real) > 200 and real[0]["tracks"] >= real[-1]["tracks"]
    assert {a["key"] for a in real} != {a["key"] for a in rel.watchlist(REPO, "calvin")}


def test_names_are_compared_without_accents_and_titles_without_their_mix():
    assert rel.norm("RÜFÜS DU SOL") == "rufus du sol" and rel.norm("Above & Beyond") == "above and beyond"
    assert rel.base_title("Brightest Lights - Edit") == "Brightest Lights"
    assert rel.base_title("Music Rises Up (Claptone Remix) [feat. X]") == "Music Rises Up"
    assert rel.same_artist("rufus", "rufus du sol") and not rel.same_artist("rufus du sol", "rufus wainwright tribute")
    assert not rel.same_artist("ab", "ab cd") and not rel.same_artist("lane 8", "lane 88")


def test_an_artist_is_matched_by_their_own_track_never_a_namesake(repo):
    fake = FakeDeezer()
    out = go(repo, fake)
    amap = json.loads((repo / "watch/krish/artists.json").read_text())
    assert amap["lane 8"]["id"] == 11 and amap["lane 8"]["how"] == "track"
    assert amap["rufus du sol"]["id"] == 22  # Deezer's older spelling, found through Innerbloom, not the tribute act
    assert amap["flight facilities"]["id"] == 33 and amap["flight facilities"]["how"] == "track"  # the plain query
    assert amap["twin name"] == {"name": "Twin Name", "id": 45, "how": "name_only", "checked": "2026-12-25"}
    assert amap["some guest"]["id"] is None and amap["some guest"]["how"] == "not_found"
    assert out["watched"] == 5 and out["matched"] == 4 and out["not_found"] == 1


def test_a_run_lists_what_is_out_in_the_window_and_says_why(repo):
    fake = FakeDeezer()
    out = go(repo, fake)
    md = (repo / "watch/krish/RELEASES.md").read_text()
    assert out["new"] == 4 and out["in_window"] == 4
    assert "- 2026-12-20 **new** · **Lane 8** · [New Single](https://www.deezer.com/album/1) (single) · 2 tracks by " \
           "Lane 8 in the playlist, melodic progressive" in md
    assert "Old Album" not in md and "Out Next Month" not in md  # outside the window; not out yet
    mixes = md.split("## Radio shows and DJ mixes")[1]
    assert "Group Therapy 700" in mixes and "Group Therapy 700" not in md.split("## Radio shows")[0]
    assert "Matched by name only, so check before trusting (1): Twin Name." in md
    assert "Not found on Deezer, so not watched (1): Some Guest." in md
    assert md.index("2026-12-20") < md.index("2026-12-10") < md.index("2026-12-01")


def test_a_second_run_asks_only_for_releases_and_flags_only_what_is_new(repo):
    fake = FakeDeezer()
    go(repo, fake)
    first = len(fake.urls)
    assert go(repo, fake)["new"] == 0 and (repo / "watch/krish/RELEASES.md").read_text().count("**new**") == 3
    first = len(fake.urls)  # a same-day rerun keeps the day's flags
    fake.albums[22].append((7, "Brand New", "2026-12-31", "single"))
    out = rel.run(repo, "krish", source=rel.Deezer(fetch=fake.fetch, pause=0), today="2027-01-01")
    assert out["new"] == 1 and len(fake.urls) - first == 4  # one albums call per matched artist, no searches
    md = (repo / "watch/krish/RELEASES.md").read_text()
    assert md.count("**new**") == 1 and "2026-12-31 **new** · **RÜFÜS DU SOL** · [Brand New]" in md
    state = json.loads((repo / "watch/krish/releases.json").read_text())
    assert state["releases"]["1"]["first_seen"] == "2026-12-25" and state["source"] == "Deezer public API"


def test_one_artist_failing_does_not_lose_the_rest(repo):
    fake = FakeDeezer()
    fake.fail = {11}
    out = go(repo, fake)
    assert out["failed_artists"] == 1 and out["new"] == 2
    assert "Innerbloom XI" in (repo / "watch/krish/RELEASES.md").read_text()


def test_the_command_reports_an_unknown_playlist(tmp_path):
    r = CliRunner().invoke(main, ["watch", "releases", "--actor", "krish", "--repo", str(tmp_path)])
    assert r.exit_code == 2 and "error: playlist_unavailable" in r.output


def test_committed_lists_are_well_formed_and_public_only():
    from trackcard.engine import privacy
    for who in ("krish", "calvin"):
        d = REPO / "watch" / who
        if not d.exists():
            continue
        state = json.loads((d / "releases.json").read_text())
        assert all(r["link"].startswith("https://www.deezer.com/album/") for r in state["releases"].values())
        assert privacy.scan((d / "RELEASES.md").read_text() + (d / "artists.json").read_text()) == []
