"""Command line: `trackcard analyze` and `trackcard mcp`."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import click

from . import __version__
from .audio import TrackcardError


@click.group()
@click.version_option(__version__, prog_name="trackcard")
def main() -> None:
    """trackcard: listens to a WAV bounce and writes a track card an AI can read."""


@main.command()
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--json", "json_too", is_flag=True, help="Also write <name>.trackcard.json.")
@click.option("--out", "out_dir", type=click.Path(path_type=Path, file_okay=False), default=None,
              help="Folder for the card (default: next to the WAV).")
@click.option("--no-stems", is_flag=True, help="Skip Demucs stem separation (much faster, less detail).")
@click.option("--sections", "sections_mode", type=click.Choice(["auto", "allin1", "laplacian"]), default="auto",
              show_default=True, help="Section method. auto = allin1 if installed, else Laplacian.")
@click.option("--print", "print_card", is_flag=True, help="Also print the card to stdout.")
@click.option("--bpm", type=float, default=None, help="Project tempo, if you know it. Overrides the measurement.")
@click.option("--key", "key", default=None, help="Key, if you know it: 'D minor', 'Dm', 'F# major', 'Bb' or '7A'.")
def analyze(path: Path, json_too: bool, out_dir: Path | None, no_stems: bool, sections_mode: str, print_card: bool,
            bpm: float | None, key: str | None) -> None:
    """Analyse PATH (a WAV bounce) and write <name>.trackcard.md."""
    from .card import to_markdown, write_card
    from .pipeline import analyze as run

    t0 = time.time()

    def progress(msg: str) -> None:
        click.echo(f"[{time.time() - t0:5.0f}s] {msg}...", err=True)

    try:
        card = run(path, sections_mode=sections_mode, stems=not no_stems, progress=progress, bpm=bpm, key=key)
        written = write_card(card, Path(path), out_dir, json_too)
    except TrackcardError as exc:
        click.echo(f"trackcard: error: {exc}", err=True)
        sys.exit(1)
    except Exception as exc:  # never fail silently
        click.echo(f"trackcard: unexpected error: {type(exc).__name__}: {exc}", err=True)
        sys.exit(2)
    for n in card.notes:
        click.echo(f"note: {n}", err=True)
    for p in written:
        click.echo(f"wrote {p}", err=True)
    if print_card:
        click.echo(to_markdown(card))


@main.command()
def mcp() -> None:
    """Run the MCP server on stdio (five tools: measure a track, read a brief or the approved rules, prepare a plan)."""
    from .mcp_server import run

    run()


@main.group()
def brain() -> None:
    """The Music Brain: evidence -> patterns -> proposed rules -> approved rules (taste/brain/)."""


_TASTE = click.option("--taste", "taste_dir", type=click.Path(path_type=Path, file_okay=False), default=Path("taste"),
                      show_default=True, help="The taste/ folder.")


def _load(taste_dir: Path):
    from . import brain as br
    b = br.load(taste_dir)
    problems = br.check(b)
    if problems:
        for p in problems:
            click.echo(f"evidence problem: {p}", err=True)
        sys.exit(1)
    return br, b


@brain.command("check")
@_TASTE
def brain_check(taste_dir: Path) -> None:
    """Validate the evidence log against the vocabulary (quotes must match the words exactly)."""
    _, b = _load(taste_dir)
    click.echo(f"ok: {len(b.evidence)} evidence rows, {len(b.tracks)} playlist tracks, {len(b.claims)} claims")


@brain.command("render")
@_TASTE
def brain_render(taste_dir: Path) -> None:
    """Recount patterns and write taste/APPROVED.md and taste/brain/PATTERNS.md."""
    br, b = _load(taste_dir)
    br.write_views(b)
    click.echo("wrote APPROVED.md and brain/PATTERNS.md")


@brain.command("propose")
@_TASTE
def brain_propose(taste_dir: Path) -> None:
    """Propose this week's rules (at most the weekly budget in policy.json), freeze them, and re-render."""
    br, b = _load(taste_dir)
    new = br.propose(b)
    br.save(b)
    br.write_views(b)
    if not new:
        click.echo("nothing new to propose this week")
    for c in new:
        click.echo(f"proposed {c['id']}: {c['text']}")


def _decide(taste_dir: Path, claim_id: str, accept: bool, why: str) -> None:
    br, b = _load(taste_dir)
    try:
        c = br.decide(b, claim_id, accept, why)
    except br.BrainError as e:
        click.echo(f"error: {e}", err=True)
        sys.exit(1)
    br.save(b)
    br.write_views(b)
    click.echo(f"{c['id']}: {c['status']}")


@brain.command("accept")
@click.argument("claim_id")
@_TASTE
def brain_accept(claim_id: str, taste_dir: Path) -> None:
    """Accept a proposed rule; it moves into taste/APPROVED.md."""
    _decide(taste_dir, claim_id, True, "")


@brain.command("reject")
@click.argument("claim_id")
@click.option("--why", default="", help="Why it is wrong; kept with the claim.")
@_TASTE
def brain_reject(claim_id: str, why: str, taste_dir: Path) -> None:
    """Reject a proposed rule; it is never proposed again."""
    _decide(taste_dir, claim_id, False, why)


@main.group()
def engine() -> None:
    """The production engine: Drive in, measured productions and briefs out (engine/README.md)."""


_CONFIG = click.option("--config", "config_path", type=click.Path(path_type=Path, dir_okay=False), default=None,
                       help="Worker config (default: $ENGINE_CONFIG or ~/.music-watcher/engine.json).")
_LISTING = click.option("--listing", type=click.Path(path_type=Path, dir_okay=False), default=None,
                        help="Read a saved rclone lsjson listing instead of Drive (dry runs and tests).")
_CLONE = click.option("--clone", type=click.Path(path_type=Path, file_okay=False), default=None,
                      help="The repository checkout to read and write (default: the config's, else here).")


def _engine_setup(config_path, listing, clone):
    from .engine import config as ec
    from .engine.sources import FixtureSource, RcloneSource
    try:
        cfg = ec.load(config_path, clone=clone, require_drive=listing is None)
    except ec.ConfigError as e:
        click.echo(f"engine: {e}", err=True)
        sys.exit(2)
    return cfg, (FixtureSource(cfg, listing) if listing else RcloneSource(cfg))


@engine.command("plan")
@_CONFIG
@_LISTING
@_CLONE
def engine_plan(config_path, listing, clone) -> None:
    """Classify what is in Drive (new track, new version, question) without measuring or writing anything."""
    from .engine.run import plan_rows
    from .engine.sources import SourceError
    cfg, src = _engine_setup(config_path, listing, clone)
    try:
        rows, lst = plan_rows(cfg, src, cfg.clone)
    except SourceError as e:
        click.echo(f"engine: listing stopped: {e}", err=True)
        sys.exit(1)
    for r in sorted(rows, key=lambda r: (r.get("project") or "~", r["date"], r["name"])):
        extra = f" ({r['reason']})" if r.get("reason") else ""
        v = f" v{r['version']}" if r.get("version") else ""
        click.echo(f"{r['decision']:<12} {r.get('project') or '-':<22} {r['date']} ({r['date_source']}){v} "
                   f"note={r['note'] or '-'} folder={r['folder']} by={r['who']} key={r['key']}  {r['name']}{extra}")
    click.echo(f"{len(rows)} production file(s); {lst.ignored} file(s) of other kinds not read; "
               f"{lst.other_folders} in other subfolders; {sum(1 for i in lst.items if i.kind != 'audio')} inspiration item(s)")


@engine.command("run")
@_CONFIG
@_LISTING
@_CLONE
@click.option("--publish", is_flag=True, help="Reset the clone to main, then commit and push the rolling PR (worker).")
def engine_run(config_path, listing, clone, publish) -> None:
    """Measure new bounces and drops, write briefs and STATUS, and (with --publish) update the engine's PR."""
    from .engine.run import Engine, locked
    from .engine.words import words_stage
    cfg, src = _engine_setup(config_path, listing, clone)
    try:
        with locked(cfg):
            res = Engine(cfg, src).run(publish=publish, words=words_stage)
    except RuntimeError as e:
        click.echo(f"engine: {e}", err=True)
        sys.exit(1)
    click.echo(f"measured {len(res.measured)}; wrote {len(set(res.written))} file(s)")
    sys.exit(res.code)


@engine.command("doctor")
@_CONFIG
def engine_doctor(config_path) -> None:
    """Check everything a run needs, read only, and name the fix for each thing that is wrong."""
    from .engine.setup import doctor, render
    checks = doctor(config_path)
    click.echo(render(checks))
    sys.exit(1 if any(c.ok is False for c in checks) else 0)


@engine.command("setup")
@_CONFIG
@_CLONE
@click.option("--remote", default="gdrive", show_default=True, help="The rclone remote for Google Drive.")
@click.option("--rclone", "rclone_cmd", default="rclone", show_default=True)
def engine_setup(config_path, clone, remote, rclone_cmd) -> None:
    """Switch the engine on (worker): find the folders, name the owners, write the private config, install the timer.

    Asks before every step that changes the machine or publishes. Never prints a Drive id or an email address."""
    import subprocess

    from .engine.setup import IO, run_setup
    io = IO(echo=click.echo, confirm=lambda q, d: click.confirm(q, default=d),
            prompt=lambda q, d: click.prompt(q, default=d),
            secret=lambda q: click.prompt(q, hide_input=True, default="", show_default=False),
            run=lambda cmd: subprocess.run(cmd).returncode)
    sys.exit(run_setup(io, config_path, clone, remote, rclone_cmd))


@engine.command("resume")
@_CONFIG
def engine_resume(config_path) -> None:
    """Clear a pause (after a PR was closed without merging, or someone else committed to the engine's branch)."""
    from .engine import config as ec
    from .engine.run import resume
    click.echo(resume(ec.load(config_path, require_drive=False)))


@main.group()
def watch() -> None:
    """The watcher: new music from the artists a person already plays (watch/README.md)."""


@watch.command("releases")
@click.option("--actor", type=click.Choice(["krish", "calvin"]), required=True)
@click.option("--days", default=45, show_default=True, help="How far back the list reaches.")
@click.option("--limit", default=None, type=int, help="Watch only the top N artists (a quick try).")
@click.option("--repo", type=click.Path(path_type=Path, file_okay=False), default=None,
              help="The music-watcher checkout (default: $TRACKCARD_REPO, else this package's checkout).")
def watch_releases(actor: str, days: int, limit: int | None, repo: Path | None) -> None:
    """Write watch/<actor>/RELEASES.md: what the artists in this person's playlist have put out lately."""
    import json as _json

    from .mcp_server import repo_root
    from .watch import releases
    try:
        out = releases.run(repo.resolve() if repo else repo_root(), actor, window_days=days, limit=limit)
    except releases.WatchError as e:
        click.echo(f"error: {e}", err=True)
        sys.exit(2)
    click.echo(_json.dumps(out, indent=2))


@main.group()
def produce() -> None:
    """The private producer: context, bounded plans, manual candidate import, decisions (docs/producer/)."""


_REPO = click.option("--repo", type=click.Path(path_type=Path, file_okay=False), default=None,
                     help="The music-watcher checkout (default: $TRACKCARD_REPO, else this package's checkout).")


def _produce(fn):
    """Run a producer step; print its JSON, or `error: <code>` and exit 2. Never prints an exception's text."""
    import json as _json

    from .producer.contracts import ProducerError
    try:
        out = fn()
    except ProducerError as e:
        click.echo(f"error: {e.code}", err=True)
        sys.exit(2)
    except TrackcardError:
        click.echo("error: source_revision_unavailable", err=True)
        sys.exit(2)
    click.echo(_json.dumps(out, indent=2, ensure_ascii=False, sort_keys=True))


def _repo(repo: Path | None) -> Path:
    from .mcp_server import repo_root
    return repo.resolve() if repo else repo_root()


@produce.command("context")
@click.option("--actor", type=click.Choice(["krish", "calvin"]), required=True)
@click.option("--project", default=None, help="The project's slug; omit for a new idea with no brief.")
@_REPO
def produce_context(actor: str, project: str | None, repo: Path | None) -> None:
    """Freeze the source revision, the brief and this person's accepted rules (read only)."""
    from .producer import service
    _produce(lambda: service.context_view(_repo(repo), actor, project))


@produce.command("menu")
@click.option("--actor", type=click.Choice(["krish", "calvin"]), required=True)
@click.option("--project", default=None, help="A project's slug: adds its tempo, key and gaps.")
@click.option("--find", "find_text", default=None, metavar="ARTIST OR TITLE",
              help="Look a playlist track up and return its measured traits instead of the menu.")
@_REPO
def produce_menu(actor: str, project: str | None, find_text: str | None, repo: Path | None) -> None:
    """The studio brief's one-tap options, from this person's own taste files (read only)."""
    from .producer import menu
    if find_text is not None:
        _produce(lambda: {"query": find_text, "matches": menu.find(_repo(repo), actor, find_text)})
    else:
        _produce(lambda: menu.menu(_repo(repo), actor, project))


@produce.command("trials")
@_REPO
def produce_trials(repo: Path | None) -> None:
    """The battle test: every trial's latest result and the next one to run (docs/producer/BATTLE_TEST.md)."""
    from .producer import trials
    _produce(lambda: trials.board(_repo(repo)))


@produce.command("record")
@click.argument("trial")
@click.option("--verdict", type=click.Choice(["pass", "fail", "inconclusive"]), required=True)
@click.option("--measure", "measures", multiple=True, required=True, metavar="NAME=VALUE",
              help="One of the trial's measures; repeat for each.")
@click.option("--note", default="", help="What happened, in plain words. No ids, links or balances.")
@click.option("--spent", default="", help="What the run spent, e.g. '10 Suno credits'.")
@click.option("--by", type=click.Choice(["krish", "calvin", "claude"]), required=True)
@_REPO
def produce_record(trial, verdict, measures, note, spent, by, repo):
    """Append one trial run to docs/producer/trials.jsonl (public: refuses ids, links and contact details)."""
    from .producer import trials
    from .producer.contracts import ProducerError

    def go():
        pairs = {}
        for m in measures:
            name, eq, value = m.partition("=")
            if not eq or not name.strip():
                raise ProducerError("measure_unknown")
            pairs[name.strip()] = value.strip()
        return trials.record(_repo(repo), trial, verdict, pairs, note, by, spent)
    _produce(go)


@produce.command("compare")
@click.argument("source", type=click.Path(path_type=Path, dir_okay=False))
@click.argument("candidate", type=click.Path(path_type=Path, dir_okay=False))
@click.option("--region", nargs=2, type=float, default=None, metavar="START_S END_S",
              help="The edited range in seconds: measures change inside it and outside it.")
@click.option("--no-cards", is_flag=True, help="Skip the tempo and key read (faster).")
def produce_compare(source: Path, candidate: Path, region, no_cards: bool) -> None:
    """Measure a candidate against its source: chroma similarity, tempo and key relation, region change in dB."""
    from .producer import measure
    _produce(lambda: measure.compare(source, candidate, tuple(region) if region else None, cards=not no_cards))


@produce.command("plan")
@click.argument("intent_file", type=click.Path(path_type=Path, dir_okay=False, exists=True))
@click.option("--source", "source_file", type=click.Path(path_type=Path, dir_okay=False, exists=True), default=None,
              help="The owned original idea; only its sha256 enters the plan.")
@_REPO
def produce_plan(intent_file: Path, source_file: Path | None, repo: Path | None) -> None:
    """Prepare one bounded plan from a structured intent (JSON). Saves it privately; dispatches nothing."""
    import json as _json

    from .producer import service
    from .producer.contracts import ProducerError, sha256_file

    def go():
        try:
            intent = _json.loads(intent_file.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ProducerError("intent_invalid") from None
        if source_file is not None and isinstance(intent, dict):
            intent["source_asset_sha256"] = sha256_file(source_file)
        return service.prepare_plan(_repo(repo), intent)
    _produce(go)


@produce.command("check")
@click.argument("plan_id")
@_REPO
def produce_check(plan_id: str, repo: Path | None) -> None:
    """Re-check a saved plan against today's sources and say whether it could be dispatched."""
    from .producer import service
    _produce(lambda: service.check_plan(_repo(repo), plan_id))


@produce.command("import")
@click.argument("file", type=click.Path(path_type=Path, dir_okay=False))
@click.option("--plan", "plan_id", required=True)
@click.option("--op", "op_id", required=True, help="The plan operation this file answers, e.g. op-3.")
@click.option("--source", type=click.Choice(["manual", "suno", "splice", "soundverse"]), required=True,
              help="Where the file came from, as declared. A declaration verifies nothing.")
@click.option("--provenance", required=True, help="How it was obtained, in plain words.")
@click.option("--status", "declared_status", type=click.Choice(["preview", "full", "stem", "unknown"]),
              default="unknown", show_default=True)
@click.option("--import-root", type=click.Path(path_type=Path, file_okay=False), default=None,
              help="The folder imports may come from (default: $MUSIC_PRODUCER_IMPORT_ROOT).")
@click.option("--provider-handle", default=None, help="The provider's id for it, kept privately.")
@_REPO
def produce_import(file, plan_id, op_id, source, provenance, declared_status, import_root, provider_handle, repo):
    """Copy one candidate file into the private media store, hashed and linked to its plan. The original stays."""
    import os

    from .producer import assets
    from .producer.contracts import ProducerError, project

    def go():
        root = import_root or os.environ.get("MUSIC_PRODUCER_IMPORT_ROOT")
        if not root:
            raise ProducerError("root_invalid")
        r = _repo(repo)
        roots = assets.ProducerRoots.from_env(r)
        plan = assets.load(roots, "plans", plan_id, "ProductionPlan", "plan_not_found")
        return project(assets.import_candidate(roots, Path(file), Path(root), plan, op_id, source, provenance,
                                               declared_status, provider_handle))
    _produce(go)


@produce.command("decide")
@click.argument("candidate_id")
@click.argument("decision", type=click.Choice(["keep", "reject", "refine"]))
@click.option("--actor", type=click.Choice(["krish", "calvin"]), required=True)
@click.option("--why", default="", help="Why, or for refine: the change wanted.")
@_REPO
def produce_decide(candidate_id, decision, actor, why, repo):
    """Record a person's keep, reject or refine for this project. Changes no taste rule."""
    from .producer import assets
    from .producer.contracts import project
    _produce(lambda: project(assets.record_decision(assets.ProducerRoots.from_env(_repo(repo)), candidate_id,
                                                    decision, actor, why)))


if __name__ == "__main__":
    main()
