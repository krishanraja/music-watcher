"""`trackcard engine doctor` and `setup`: switching the engine on, with a fake rclone, gh and systemctl. No network."""
import json
import os
import stat
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

from engine_helpers import CALVIN, INSP_FOLDER, KRISH, PROD_FOLDER, STRANGER, entry, fake_id, git
from trackcard.cli import main
from trackcard.engine import setup as es

FAKE = '''#!{py}
import json, os, sys
d = json.load(open(os.environ["FAKE_TOOLS"]))
a = sys.argv[1:]
name = os.path.basename(sys.argv[0])
if name == "gh":
    print(d.get("push", "true")); sys.exit(0)
if name != "rclone":
    sys.exit(0)
if a[0] == "listremotes":
    print("\\n".join(r + ":" for r in d["remotes"])); sys.exit(0)
if a[0] == "lsjson":
    root = next((x.split("=", 1)[1] for x in a if x.startswith("--drive-root-folder-id=")), "root")
    rows = d["folders"].get(root)
    if rows is None:
        sys.exit(3)
    if "--dirs-only" in a:
        rows = [r for r in rows if r.get("IsDir") and "/" not in r["Path"]]
    if "--files-only" in a:
        rows = [r for r in rows if not r.get("IsDir")]
    if d.get("no_metadata"):
        rows = [dict(r, Metadata={{}}) for r in rows]
    print(json.dumps(rows)); sys.exit(0)
sys.exit(2)
'''


def drive(owners=(KRISH, CALVIN)):
    prod = [entry("i", "Inspiration", isdir=True) | {"ID": INSP_FOLDER},
            entry("a", "Archive", isdir=True),
            entry(1, "Closure v1.wav", owner=owners[0]),
            entry(2, "Closure v2.wav", owner=owners[-1], btime="2026-11-20T10:00:00Z"),
            entry(3, "Old Beat.wav", path="Archive/Old Beat.wav", owner=owners[0])]
    insp = [entry(9, "drop.txt", mime="text/plain", owner=owners[0], size=80)]
    root = [entry("p", "Music Production", isdir=True) | {"ID": PROD_FOLDER}, entry("x", "Photos", isdir=True)]
    return {"remotes": ["gdrive"], "folders": {"root": root, PROD_FOLDER: prod, INSP_FOLDER: insp}}


@pytest.fixture
def box(tmp_path, monkeypatch):
    """A home with fake tools on PATH, an engine clone of this repository's shape, and no real systemctl."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    for name in ("rclone", "gh", "trackcard", "yt-dlp", "ffmpeg"):
        p = bin_ / name
        p.write_text(FAKE.format(py=sys.executable))
        p.chmod(0o755)
    data = tmp_path / "tools.json"
    data.write_text(json.dumps(drive()))
    monkeypatch.setenv("FAKE_TOOLS", str(data))
    monkeypatch.setenv("PATH", f"{bin_}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("HOME", str(tmp_path))
    clone = tmp_path / "engine" / "music-watcher"
    clone.mkdir(parents=True)
    git(clone, "init", "-q", "-b", "main")
    git(clone, "remote", "add", "origin", "https://github.com/krishanraja/music-watcher")
    real_which = es.shutil.which
    monkeypatch.setattr(es.shutil, "which", lambda x: None if x == "systemctl" else real_which(x))
    return {"tmp": tmp_path, "data": data, "clone": clone, "config": tmp_path / ".music-watcher" / "engine.json"}


class Script:
    """Scripted answers; records everything shown and every command the setup wanted to run."""

    def __init__(self, confirms=(), prompts=(), secrets=()):
        self.confirms, self.prompts, self.secrets = list(confirms), list(prompts), list(secrets)
        self.shown, self.ran, self.asked = [], [], []

    def io(self):
        def confirm(q, d):
            self.asked.append(q)
            return self.confirms.pop(0) if self.confirms else d

        def prompt(q, d):
            self.asked.append(q)
            return self.prompts.pop(0) if self.prompts else d

        def secret(q):
            self.asked.append(q)
            return self.secrets.pop(0) if self.secrets else ""

        def run(cmd):
            self.ran.append(cmd)
            return 0
        return es.IO(echo=self.shown.append, confirm=confirm, prompt=prompt, secret=secret, run=run)

    @property
    def text(self):
        return "\n".join(map(str, self.shown + self.asked))


PRIVATE = (KRISH, CALVIN, STRANGER, PROD_FOLDER, INSP_FOLDER, fake_id(1))


def test_masking_and_folder_links():
    assert es.mask_email("krish.test@example.com") == "k•••@e•••.com" and "@" not in es.mask_email("nonsense")
    fid = "1AbCdEfGhIjKlMnOpQrStUvWxYz_-12345"
    assert es.folder_id(f"https://drive.google.com/drive/folders/{fid}?usp=sharing") == fid
    assert es.folder_id(f"https://drive.google.com/open?id={fid}") == fid and es.folder_id(fid) == fid
    assert es.folder_id("my music folder") is None and es.folder_id("") is None


def test_doctor_without_a_config_points_at_setup(box):
    r = CliRunner().invoke(main, ["engine", "doctor"])
    assert r.exit_code == 1 and "fix: run `trackcard engine setup`" in r.output


def test_setup_finds_the_folders_names_the_owners_and_writes_a_private_config(box):
    s = Script(prompts=["krish", "calvin"])
    assert es.run_setup(s.io(), box["config"], box["clone"]) == 0
    cfg = json.loads(box["config"].read_text())
    assert cfg["productions_folder"] == PROD_FOLDER and cfg["inspiration_folders"] == [INSP_FOLDER]
    assert cfg["people"] == {KRISH: "krish", CALVIN: "calvin"} and cfg["remote"] == "gdrive"
    assert stat.S_IMODE(box["config"].stat().st_mode) == 0o600
    assert not any(p in s.text for p in PRIVATE)  # nothing private is ever shown
    assert "k•••@e•••.com owns 2 file(s)" in s.text and "found \"Music Production\" in My Drive" in s.text
    assert "ok    drive listing          2 bounce(s), 1 inspiration item(s)" in s.text or "drive listing" in s.text
    staged = box["tmp"] / ".music-watcher" / "engine" / "units"
    service = (staged / "music-engine.service").read_text()
    assert "engine run --publish" in service and f"ENGINE_CONFIG={box['config']}" in service
    assert f"PYTHONPATH={box['clone'] / 'src'}" in service and "OnCalendar=*:0/15" in (staged / es.ENGINE_TIMER).read_text()
    assert s.ran == []  # no systemctl here: nothing was run


def test_setup_asks_before_it_touches_the_machine_and_retires_the_inspo_watcher(box, monkeypatch):
    monkeypatch.setattr(es.shutil, "which", lambda x: f"/usr/bin/{x}")
    s = Script(prompts=["krish", "calvin"], confirms=[False])  # "Run these now?" -> no
    assert es.run_setup(s.io(), box["config"], box["clone"]) == 0 and s.ran == []
    assert f"sudo systemctl disable --now {es.INSPO_TIMER}" in s.text
    s = Script(confirms=[True, True, False], prompts=["krish", "calvin"])  # redo config, install, do not run now
    assert es.run_setup(s.io(), box["config"], box["clone"]) == 0
    flat = [" ".join(c) for c in s.ran]
    assert flat.index(f"sudo systemctl disable --now {es.INSPO_TIMER}") < flat.index(
        f"sudo systemctl enable --now {es.ENGINE_TIMER}") and not any("engine run" in c for c in flat)
    assert box["config"].with_suffix(".json.bak").exists()
    s = Script(confirms=[True, True, True], prompts=["krish", "calvin"])
    es.run_setup(s.io(), box["config"], box["clone"])
    assert s.ran[-1][-5:] == ["engine", "run", "--publish", "--config", str(box["config"])]


def test_setup_takes_a_pasted_link_when_the_folder_has_another_name(box):
    d = drive()
    d["folders"]["root"][0]["Name"] = "Beats 2026"
    box["data"].write_text(json.dumps(d))
    s = Script(prompts=["krish", "calvin"], secrets=["nonsense", f"https://drive.google.com/drive/folders/{PROD_FOLDER}"])
    assert es.run_setup(s.io(), box["config"], box["clone"]) == 0
    assert json.loads(box["config"].read_text())["productions_folder"] == PROD_FOLDER
    assert "does not look like a Drive folder link" in s.text and PROD_FOLDER not in s.text


def test_setup_stops_with_a_plain_reason(box):
    d = drive()
    d["remotes"] = []
    box["data"].write_text(json.dumps(d))
    s = Script()
    assert es.run_setup(s.io(), box["config"], box["clone"]) == 1 and "rclone config" in s.text
    box["data"].write_text(json.dumps(drive() | {"no_metadata": True}))
    s = Script()
    assert es.run_setup(s.io(), box["config"], box["clone"]) == 1 and "Update rclone" in s.text
    assert not box["config"].exists()


def test_doctor_names_each_fault_and_its_fix_without_leaking(box):
    assert es.run_setup(Script(prompts=["krish", "calvin"]).io(), box["config"], box["clone"]) == 0
    ok = CliRunner().invoke(main, ["engine", "doctor", "--config", str(box["config"])])
    assert ok.exit_code == 0 and "ready: the engine can run" in ok.output, ok.output

    box["data"].write_text(json.dumps(drive(owners=(KRISH, STRANGER)) | {"push": "false"}))
    box["config"].chmod(0o644)
    (box["clone"] / "stray.txt").write_text("x")
    state = box["tmp"] / ".music-watcher" / "engine" / "state.json"
    state.write_text(json.dumps({"paused": {"why": "pr_closed_unmerged", "pr": 7}}))
    bad = CliRunner().invoke(main, ["engine", "doctor", "--config", str(box["config"])])
    out = bad.output
    assert bad.exit_code == 1 and "5 check(s) to fix" in out, out
    for needle in ("chmod 600", "1 file(s) by an owner not in `people`", "gh auth login", "local edits found",
                   "paused: pr_closed_unmerged", "trackcard engine resume"):
        assert needle in out, needle
    assert not any(p in out for p in PRIVATE)

    box["data"].write_text(json.dumps(drive() | {"no_metadata": True}))
    out = CliRunner().invoke(main, ["engine", "doctor", "--config", str(box["config"])]).output
    assert "metadata_missing" in out and "update rclone" in out


def test_the_setup_command_itself_runs_end_to_end(box):
    r = CliRunner().invoke(main, ["engine", "setup", "--config", str(box["config"]), "--clone", str(box["clone"])],
                           input="krish\ncalvin\n")
    assert r.exit_code == 0, r.output
    assert json.loads(box["config"].read_text())["people"] == {KRISH: "krish", CALVIN: "calvin"}
    assert "ready: the engine can run" in r.output and not any(p in r.output for p in PRIVATE)


def test_the_readme_names_the_commands():
    text = (Path(__file__).resolve().parents[1] / "engine" / "README.md").read_text()
    assert "trackcard engine setup" in text and "trackcard engine doctor" in text
