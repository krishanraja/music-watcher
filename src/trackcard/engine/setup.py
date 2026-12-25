"""Switch the production engine on in one command, and say exactly what stands in its way.

`trackcard engine doctor` checks, read only, everything a run needs: the private config, the clone, the tools, Drive
access with the metadata the engine refuses to run without, who owns the files, push access, disk, the timers and the
last run. Each failed check names its fix.

`trackcard engine setup` walks a worker session through the rest: it finds the Music Production folder and its
Inspiration folder in Drive by name, asks who owns the files (masked), writes the private config, then checks it,
installs the timer while retiring the Music Inspo watcher (Krish's ruling, 2026-11-16), and offers the first published
run. Every step that changes the machine or publishes asks first.

Neither ever prints a Drive id or an email address: this repository is public, and a session's transcript is a chat
log (AGENTS.md, "The production engine"). Emails are shown masked, ids not at all.
"""
from __future__ import annotations

import getpass
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from . import config as ec

REPO_SLUG = "krishanraja/music-watcher"
CLONE_URL = f"https://github.com/{REPO_SLUG}"
DEFAULT_CLONE = "~/engine/music-watcher"
MIN_FREE_GB = 3
UNIT_DIR = Path("/etc/systemd/system")
INSPO_TIMER = "music-inspo.timer"
ENGINE_TIMER = "music-engine.timer"
FOLDER_ID = re.compile(r"(?:/folders/|[?&]id=)([A-Za-z0-9_-]{10,})")
BARE_ID = re.compile(r"^[A-Za-z0-9_-]{10,}$")


@dataclass
class Check:
    name: str
    ok: bool | None  # None: could not tell here, or not needed yet
    detail: str
    fix: str = ""


def mask_email(e: str) -> str:
    """k•••@g•••.com: enough to recognise an account, not enough to read it back."""
    user, _, dom = (e or "").partition("@")
    host, _, tld = dom.rpartition(".")
    return f"{user[:1]}•••@{host[:1]}•••.{tld}" if user and host else "•••"


def folder_id(text: str) -> str | None:
    """A Drive folder id from a pasted link or a bare id."""
    t = (text or "").strip()
    m = FOLDER_ID.search(t)
    if m:
        return m.group(1)
    return t if BARE_ID.match(t) else None


def _run(cmd: list[str], timeout: int = 120, cwd: Path | None = None) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    except (OSError, subprocess.TimeoutExpired):
        return None


def _redact(text: str, secrets: set[str]) -> str:
    for s in secrets:
        if s:
            text = text.replace(s, "<private>")
    return re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", lambda m: mask_email(m.group(0)), text)


# ---------------------------------------------------------------- Drive, through rclone

def rclone_dirs(rclone: list[str], remote: str, folder: str | None = None) -> list[dict]:
    """Folders directly inside `folder` (My Drive's root when None): [{"name", "id"}]."""
    cmd = [*rclone, "lsjson", f"{remote}:", "--dirs-only", "--max-depth", "1"]
    if folder:
        cmd.append(f"--drive-root-folder-id={folder}")
    r = _run(cmd)
    if r is None or r.returncode != 0:
        return []
    try:
        return [{"name": e.get("Name", ""), "id": e.get("ID", "")} for e in json.loads(r.stdout or "[]")]
    except json.JSONDecodeError:
        return []


def rclone_owners(rclone: list[str], remote: str, folders: list[str]) -> dict[str, int]:
    """Lowercased owner email -> files owned, across the given folders (two levels, as the engine reads them)."""
    counts: dict[str, int] = {}
    for f in folders:
        r = _run([*rclone, "lsjson", f"{remote}:", "-R", "--max-depth", "2", "-M", "--files-only",
                  f"--drive-root-folder-id={f}"], timeout=300)
        if r is None or r.returncode != 0:
            continue
        try:
            entries = json.loads(r.stdout or "[]")
        except json.JSONDecodeError:
            continue
        for e in entries:
            o = str((e.get("Metadata") or {}).get("owner") or "").strip().lower()
            if o:
                counts[o] = counts.get(o, 0) + 1
    return counts


# ---------------------------------------------------------------- doctor

def doctor(config_path: str | Path | None = None) -> list[Check]:
    checks: list[Check] = []
    path = Path(os.path.expanduser(str(config_path or os.environ.get("ENGINE_CONFIG") or ec.DEFAULT_PATH)))
    try:
        cfg = ec.load(path)
    except ec.ConfigError as e:
        checks.append(Check("config", False, str(e), "run `trackcard engine setup`"))
        return checks
    secrets = cfg.private_values()
    mode = path.stat().st_mode & 0o777
    checks.append(Check("config", mode & 0o077 == 0, f"{path} (mode {mode:o})",
                        "" if mode & 0o077 == 0 else f"chmod 600 {path}: it holds folder ids and emails"))

    git = ["git", "-C", str(cfg.clone)]
    r = _run([*git, "remote", "get-url", "origin"])
    is_clone = bool(r and r.returncode == 0 and REPO_SLUG in r.stdout)
    checks.append(Check("clone", is_clone, str(cfg.clone),
                        "" if is_clone else f"git clone {CLONE_URL} {cfg.clone}"))
    if is_clone:
        r = _run([*git, "status", "--porcelain"])
        clean = bool(r and r.returncode == 0 and not r.stdout.strip())
        checks.append(Check("clone clean", clean, "no local edits" if clean else "local edits found",
                            "" if clean else "the engine resets its clone to main: keep this clone for the engine only"))

    for name in ("rclone", "trackcard", "ytdlp", "ffmpeg", "gh"):
        exe = cfg.tool(name)[0]
        found = shutil.which(exe) or (Path(exe).exists() and exe)
        checks.append(Check(f"tool {name}", bool(found), str(found or f"{exe} not found"),
                            "" if found else f"install {exe}, or set \"{name}\" in the config to its path"))

    rclone = cfg.tool("rclone")
    r = _run([*rclone, "listremotes"])
    has_remote = bool(r and r.returncode == 0 and f"{cfg.remote}:" in r.stdout.split())
    checks.append(Check("drive remote", has_remote, f"rclone remote {cfg.remote}:",
                        "" if has_remote else f"`rclone config`: add a Google Drive remote named {cfg.remote}, "
                                              "signed in as the account that owns Music Production"))
    if has_remote:
        from .sources import RcloneSource, SourceError
        try:
            lst = RcloneSource(cfg).list()
            audio = [i for i in lst.items if i.kind == "audio"]
            unknown = sum(1 for i in lst.items if i.who == "unknown")
            checks.append(Check("drive listing", True, f"{len(audio)} bounce(s), "
                                f"{len(lst.items) - len(audio)} inspiration item(s), with owner and created time"))
            checks.append(Check("owners", unknown == 0, f"{unknown} file(s) by an owner not in `people`",
                                "" if unknown == 0 else "run `trackcard engine setup` again to name every owner"))
        except SourceError as e:
            fixes = {"metadata_missing": "update rclone (owner and created-time metadata needs a recent release)",
                     "download_failed": "check the folder ids and that the remote's account can open both folders",
                     "timeout": "Drive did not answer in time; try again"}
            checks.append(Check("drive listing", False, str(e), fixes.get(str(e), "")))

    r = _run([*cfg.tool("gh"), "api", f"repos/{REPO_SLUG}", "--jq", ".permissions.push"])
    push = bool(r and r.returncode == 0 and r.stdout.strip() == "true")
    checks.append(Check("push access", push, f"{REPO_SLUG} via gh",
                        "" if push else "`gh auth login` as an account that can push to the repository"))

    probe = cfg.work_dir
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    free = shutil.disk_usage(probe).free / 1e9
    checks.append(Check("disk", free >= MIN_FREE_GB, f"{free:.1f} GB free for {cfg.work_dir}",
                        "" if free >= MIN_FREE_GB else f"free at least {MIN_FREE_GB} GB: stems need room"))

    if shutil.which("systemctl"):
        def state(cmd: str, unit: str) -> str:
            r = _run(["systemctl", cmd, unit])
            return (r.stdout.strip() if r else "") or "unknown"
        eng, inspo = state("is-enabled", ENGINE_TIMER), state("is-active", INSPO_TIMER)
        checks.append(Check("engine timer", eng == "enabled", f"{ENGINE_TIMER}: {eng}",
                            "" if eng == "enabled" else "`trackcard engine setup` installs it"))
        checks.append(Check("inspo watcher retired", inspo != "active", f"{INSPO_TIMER}: {inspo}",
                            "" if inspo != "active" else f"sudo systemctl disable --now {INSPO_TIMER}"))
    else:
        checks.append(Check("timers", None, "no systemctl here (not the worker?)"))

    paused = None
    if cfg.state_file.exists():
        try:
            paused = json.loads(cfg.state_file.read_text()).get("paused")
        except (OSError, json.JSONDecodeError):
            paused = None
    checks.append(Check("not paused", not paused, f"paused: {paused['why']}" if paused else "running freely",
                        "merge or close the engine's PR, then `trackcard engine resume`" if paused else ""))
    for c in checks:
        c.detail, c.fix = _redact(c.detail, secrets), _redact(c.fix, secrets)
    return checks


def render(checks: list[Check]) -> str:
    mark = {True: "ok  ", False: "FAIL", None: "--  "}
    lines = [f"{mark[c.ok]}  {c.name:<22} {c.detail}" + (f"\n      fix: {c.fix}" if c.fix else "") for c in checks]
    bad = sum(1 for c in checks if c.ok is False)
    lines.append("ready: the engine can run" if not bad else f"{bad} check(s) to fix before the engine can run")
    return "\n".join(lines)


# ---------------------------------------------------------------- the units

def units(cfg_path: Path, clone: Path, python: str | None = None, user: str | None = None) -> dict[str, str]:
    python, user = python or sys.executable, user or getpass.getuser()
    service = f"""[Unit]
Description=music-watcher production engine (one run)
After=network-online.target

[Service]
Type=oneshot
User={user}
Environment=ENGINE_CONFIG={cfg_path}
Environment=PYTHONPATH={clone / 'src'}
WorkingDirectory={clone}
ExecStart={python} -m trackcard.cli engine run --publish
TimeoutStartSec=5400
"""
    timer = """[Unit]
Description=Run the music-watcher production engine every 15 minutes

[Timer]
OnCalendar=*:0/15
Persistent=true

[Install]
WantedBy=timers.target
"""
    return {"music-engine.service": service, ENGINE_TIMER: timer}


def install_commands(staged: Path) -> list[list[str]]:
    return [["sudo", "cp", str(staged / "music-engine.service"), str(staged / ENGINE_TIMER), str(UNIT_DIR)],
            ["sudo", "systemctl", "daemon-reload"],
            ["sudo", "systemctl", "disable", "--now", INSPO_TIMER],
            ["sudo", "systemctl", "enable", "--now", ENGINE_TIMER]]


# ---------------------------------------------------------------- setup (interactive; every change asks first)

@dataclass
class IO:
    """How setup talks. The CLI passes click's functions; tests pass scripted ones."""
    echo: object
    confirm: object        # (question, default) -> bool
    prompt: object         # (question, default) -> str
    secret: object         # (question) -> str, never echoed
    run: object = None     # (cmd list) -> returncode, for the commands that change the machine


def _pick_folder(io: IO, rclone: list[str], remote: str, name: str, parent: str | None, where: str) -> str | None:
    hits = [d for d in rclone_dirs(rclone, remote, parent) if d["name"].strip().lower() == name.lower() and d["id"]]
    if len(hits) == 1:
        io.echo(f"  found \"{name}\" in {where}")
        return hits[0]["id"]
    io.echo(f"  {'no' if not hits else 'more than one'} folder named \"{name}\" in {where}")
    for _ in range(3):
        got = folder_id(io.secret(f"  Paste the Drive link to {name} (hidden as you type)"))
        if got:
            return got
        io.echo("  that does not look like a Drive folder link")
    return None


def run_setup(io: IO, config_path: str | Path | None = None, clone: str | Path | None = None,
              remote: str = "gdrive", rclone_cmd: str = "rclone") -> int:
    """Returns 0 when the engine is ready (and, if agreed, switched on), 1 when a step could not be finished."""
    path = Path(os.path.expanduser(str(config_path or os.environ.get("ENGINE_CONFIG") or ec.DEFAULT_PATH)))
    rclone = [rclone_cmd]
    existing: dict = {}
    if path.exists():
        try:
            existing = json.loads(path.read_text())
        except json.JSONDecodeError:
            existing = {}
        io.echo(f"A config is already at {path}.")
        if not io.confirm("Set it up again (the old one is kept beside it as .bak)?", False):
            io.echo(render(doctor(path)))
            return 0

    io.echo("1/5  The engine's own clone")
    root = Path(os.path.expanduser(str(clone or existing.get("clone") or DEFAULT_CLONE)))
    if not (root / ".git").exists():
        if not io.confirm(f"  Clone {REPO_SLUG} into {root}?", True):
            return 1
        root.parent.mkdir(parents=True, exist_ok=True)
        if io.run(["git", "clone", CLONE_URL, str(root)]) != 0:
            io.echo("  the clone failed")
            return 1
    io.echo(f"  {root}")

    io.echo("2/5  Drive")
    r = _run([*rclone, "listremotes"])
    remotes = [x.rstrip(":") for x in (r.stdout.split() if r and r.returncode == 0 else [])]
    if remote not in remotes:
        if len(remotes) == 1 and io.confirm(f"  Use the rclone remote \"{remotes[0]}\"?", True):
            remote = remotes[0]
        else:
            io.echo(f"  no rclone remote named \"{remote}\". Run `rclone config`, add a Google Drive remote signed in "
                    "as the account that owns Music Production, then run this again.")
            return 1
    prod = _pick_folder(io, rclone, remote, "Music Production", None, "My Drive")
    if not prod:
        return 1
    insp = _pick_folder(io, rclone, remote, "Inspiration", prod, "Music Production")
    if not insp:
        return 1

    io.echo("3/5  Whose files are whose")
    owners = rclone_owners(rclone, remote, [prod])
    if not owners:
        io.echo("  Drive returned no owners. Update rclone (it needs a recent release for owner metadata) and run "
                "this again.")
        return 1
    people: dict[str, str] = {}
    for email, n in sorted(owners.items(), key=lambda kv: -kv[1]):
        who = ""
        while who not in ("krish", "calvin", "skip"):
            who = str(io.prompt(f"  {mask_email(email)} owns {n} file(s). krish, calvin or skip?",
                                existing.get("people", {}).get(email, "krish" if not people else "calvin"))).strip().lower()
        if who != "skip":
            people[email] = who
    if not people:
        io.echo("  nobody named, so nothing can be attributed")
        return 1

    io.echo("4/5  The private config")
    data = {**{k: v for k, v in existing.items() if k not in ("clone", "inspiration_folders", "productions_folder",
                                                               "people", "remote")},
            "clone": str(root), "inspiration_folders": [insp], "productions_folder": prod, "people": people,
            "remote": remote}
    data.setdefault("state_dir", str(path.parent / "engine"))  # beside the config, outside every clone
    data.setdefault("work_dir", str(Path.home() / "media" / "engine"))
    if rclone_cmd != "rclone":
        data["rclone"] = rclone_cmd
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copyfile(path, path.with_suffix(path.suffix + ".bak"))
        os.chmod(path.with_suffix(path.suffix + ".bak"), 0o600)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)
    os.chmod(path, 0o600)
    io.echo(f"  written to {path} (only you can read it; it is never committed)")

    checks = doctor(path)
    io.echo(render([c for c in checks if c.name not in ("engine timer", "inspo watcher retired", "timers")]))
    blocking = [c for c in checks if c.ok is False and c.name not in ("engine timer", "inspo watcher retired")]
    if blocking:
        io.echo("Fix the lines marked FAIL, then run `trackcard engine setup` again.")
        return 1

    io.echo("5/5  Switch it on")
    cfg = ec.load(path)
    staged = cfg.state_dir / "units"
    staged.mkdir(parents=True, exist_ok=True)
    for name, text in units(path, root).items():
        (staged / name).write_text(text)
    cmds = install_commands(staged)
    io.echo("  This installs the engine's 15-minute timer and stops the Music Inspo watcher (Krish's ruling, "
            "2026-11-16):")
    for c in cmds:
        io.echo("    " + " ".join(c))
    if not shutil.which("systemctl"):
        io.echo("  no systemctl here, so nothing was installed. The unit files are in " + str(staged))
        return 0
    if not io.confirm("  Run these now?", False):
        io.echo("  Not run. They are ready whenever you are: `trackcard engine setup` shows them again.")
        return 0
    for c in cmds:
        rc = io.run(c)
        if rc != 0 and INSPO_TIMER not in c:  # the watcher may already be gone
            io.echo(f"  stopped: `{' '.join(c)}` failed")
            return 1
    io.echo("  The engine's timer is on. Its first run starts within 15 minutes and opens the pull request "
            "`engine/updates`; engine/STATUS.md there gives the North Star its first reading.")
    if io.confirm("  Run it once now instead of waiting (it measures up to 3 bounces and publishes)?", False):
        return io.run([sys.executable, "-m", "trackcard.cli", "engine", "run", "--publish", "--config", str(path)])
    return 0
