"""Session notes: the job that files them runs the harness's own check, and takes a title and a reason.

On 7 and 11 December a note was refused only for having a title, and the job then failed on every push to main
until a later change put that right.
"""

import hashlib
import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude" / "hooks" / "harness-closeout.mjs"
WORKFLOWS = ROOT / ".github" / "workflows"

needs_node = pytest.mark.skipif(
    shutil.which("node") is None and not os.environ.get("CI"), reason="node is not installed")


@pytest.mark.parametrize("workflow", ["closeout-check.yml", "closeout-fold.yml"])
def test_the_workflow_holds_the_checks_fingerprint(workflow):
    pinned = re.findall(r"\b[0-9a-f]{64}\b", (WORKFLOWS / workflow).read_text(encoding="utf-8"))
    assert pinned == [hashlib.sha256(HOOK.read_bytes()).hexdigest()]


def step_of(workflow, name):
    """The shell text of a workflow's last step, which has this name."""
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    return textwrap.dedent(text.split(f"- name: {name}\n")[1].split("        run: |\n")[1])


class Clone:
    """A scratch clone whose main holds this repository's NOW.md and its copy of the check."""

    def __init__(self, folder):
        self.work = folder / "work"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GITHUB_REF_NAME": "main"}
        self.write({"NOW.md": (ROOT / "NOW.md").read_bytes(), str(HOOK.relative_to(ROOT)): HOOK.read_bytes()})
        self.git("init", "--quiet", "--bare", "--initial-branch=main", str(folder / "origin.git"))
        self.git("init", "--quiet", "--initial-branch=main")
        self.git("remote", "add", "origin", str(folder / "origin.git"))
        self.commit("start")

    def git(self, *args):
        ran = subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.com", *args],
                             cwd=self.work, env=self.env, check=True, capture_output=True)
        return ran.stdout.decode("utf-8")

    def write(self, files):
        for name, body in files.items():
            (self.work / name).parent.mkdir(parents=True, exist_ok=True)
            (self.work / name).write_bytes(body if isinstance(body, bytes) else body.encode("utf-8"))

    def commit(self, subject):
        self.git("add", "--all", "--force")
        self.git("commit", "--quiet", f"--message={subject}")

    def run(self, step, **env):
        ran = subprocess.run(["bash", "-e", "-c", step], cwd=self.work, env=self.env | env,
                             capture_output=True, text=True)
        return ran.returncode, ran.stdout + ran.stderr


def fold(folder, notes):
    """Run the filing job's own step with these notes waiting on main.

    Returns its exit code, what it said, the notes left on that main and the NOW.md it holds afterwards.
    """
    clone = Clone(folder)
    clone.write({f"now-notes/{name}": body for name, body in notes.items()})
    clone.commit("notes")
    clone.git("push", "--quiet", "origin", "main")
    code, said = clone.run(step_of("closeout-fold.yml", "Fold closeout notes into NOW.md"))
    clone.git("fetch", "--quiet", "origin", "main")
    left = clone.git("ls-tree", "--name-only", "origin/main", "now-notes/").split()
    return code, said, left, clone.git("show", "origin/main:NOW.md")


@needs_node
def test_a_note_may_have_a_title_and_give_its_reason(tmp_path):
    # Shortened. The two titles are word for word. The reason after "holds." is added here: notes in other
    # repositories were refused for giving one.
    code, said, left, now = fold(tmp_path, {
        "2026-12-07-producer-foundation.md":
            "# 2026-12-07: producer foundation (phase 1, offline)\n\n"
            "Status: The producer can plan a request without calling a provider.\n"
            "Next: run the first trial.\n"
            "North Star check (2026-12-07): holds.\n",
        "2026-12-11-studio-brief.md":
            "# 2026-12-11: studio brief\n\n"
            "Status: One open question starts a song sketch.\n"
            "Next: try the brief on one idea.\n"
            "North Star check (2026-12-11): holds. No bounce has a brief yet.\n",
    })
    assert (code, left) == (0, []), said
    assert "The producer can plan a request without calling a provider. (2026-12-07)" in now
    assert "One open question starts a song sketch. On the North Star: No bounce has a brief yet. (2026-12-11)" in now
    assert "producer foundation (phase 1, offline)" not in now and "2026-12-11: studio brief" not in now
    assert re.findall(r"^- Next.*$", now, re.M) == ["- Next (2026-12-11): try the brief on one idea."]
    assert re.findall(r"^- North Star check .*$", now, re.M) == ["- North Star check (2026-12-11): holds."]


@needs_node
@pytest.mark.parametrize("bad, why", [
    ("A paragraph with no label.\n\nNorth Star check (2026-12-11): holds.", "cannot place"),
    ("North Star check (2026-12-11): on track.", "needs one line"),
    ("North Star check (2026-12-11): holds. The target needs a recalibration.", "mentions a recalibration"),
])
def test_a_note_the_job_cannot_place_is_refused_and_kept(tmp_path, bad, why):
    note = f"Status: One open question starts a song sketch.\nNext: try the brief on one idea.\n\n{bad}\n"
    code, said, left, now = fold(tmp_path, {"2026-12-11-bad.md": note})
    assert code != 0 and why in said, said
    assert left == ["now-notes/2026-12-11-bad.md"]
    assert now == (ROOT / "NOW.md").read_text(encoding="utf-8")


GOOD = ("# A title\n\nStatus: One open question starts a song sketch.\nNext: try the brief on one idea.\n"
        "North Star check (2026-12-11): holds. No bounce has a brief yet.\n")
BAD = GOOD.replace("# A title", "A paragraph with no label.")


@needs_node
def test_a_bad_note_beside_a_good_one_still_fails_the_job(tmp_path):
    code, said, left, now = fold(tmp_path, {"2026-12-11-good.md": GOOD, "2026-12-12-bad.md": BAD})
    assert code != 0 and "cannot place" in said, said
    assert left == ["now-notes/2026-12-12-bad.md"] and "One open question starts a song sketch." in now


@needs_node
@pytest.mark.parametrize("note, passes", [(GOOD, True), (BAD, False)])
def test_a_pull_request_with_a_note_the_job_cannot_place_is_refused(tmp_path, note, passes):
    clone = Clone(tmp_path)
    today = clone.git("log", "-1", "--format=%cs").strip()
    clone.write({"README.md": "A change.\n", f"now-notes/{today}-note.md": note.replace("2026-12-11", today)})
    clone.commit("a change")
    code, said = clone.run(step_of("closeout-check.yml", "Status, next step and North Star check are current"),
                           BASE_SHA="HEAD~1", HEAD_SHA="HEAD", PR_BODY="", PR_AUTHOR="someone")
    assert (code == 0) is passes and ("cannot place" in said) is not passes, said
