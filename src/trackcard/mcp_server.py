"""Minimal MCP server over stdio: analyze_track, plus two read-only tools, read_brief and read_approved.

Server skeleton (low-level mcp.server.Server with list_tools / call_tool on
stdio) follows the pattern used by Stem MCP (MIT); see NOTICE.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
from pathlib import Path
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from .audio import TrackcardError

log = logging.getLogger("trackcard.mcp")
server = Server("trackcard")

TOOL = Tool(
    name="analyze_track",
    description=(
        "Listen to a local WAV bounce and return its track card: BPM, key and Camelot code, "
        "section map with bar numbers, stem activity per section, frequency balance, loudness, "
        "and a Splice brief of sounds that would fill measured gaps. Runs locally; stem "
        "separation takes roughly 1-2x the track length on CPU."
    ),
    inputSchema={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Absolute path to a WAV file on this computer."},
            "stems": {"type": "boolean", "default": True, "description": "Run Demucs stem separation (slower, more detail)."},
            "sections": {"type": "string", "enum": ["auto", "allin1", "laplacian"], "default": "auto"},
            "bpm": {"type": "number", "description": "Project tempo, if the producer gave it. Overrides the measurement."},
            "key": {"type": "string", "description": "Key, if the producer gave it, e.g. 'D minor', 'Dm', 'F# major' or '7A'."},
            "include_json": {"type": "boolean", "default": False, "description": "Append the card as JSON too."},
            "save": {"type": "boolean", "default": True, "description": "Also write <name>.trackcard.md next to the WAV."},
        },
        "required": ["path"],
    },
)


BRIEF_TOOL = Tool(
    name="read_brief",
    description=(
        "Read one production's brief from the production engine: engine/productions/<project>/BRIEF.md, and its "
        "brief.json too on request. Read only."
    ),
    inputSchema={
        "type": "object",
        "properties": {
            "project": {"type": "string", "description": "The project's slug, e.g. 'closure' (lowercase, hyphens)."},
            "include_json": {"type": "boolean", "default": False, "description": "Append brief.json as well."},
        },
        "required": ["project"],
    },
)

APPROVED_TOOL = Tool(
    name="read_approved",
    description=(
        "Read one brain's approved rules, the only rules a generator or Splice search may follow: Krish's "
        "(taste/APPROVED.md) or Calvin's (taste/calvin/APPROVED.md). Read only. Never apply one brain's rules as "
        "the other's."
    ),
    inputSchema={
        "type": "object",
        "properties": {"brain": {"type": "string", "enum": ["krish", "calvin"]}},
        "required": ["brain"],
    },
)

TOOLS = [TOOL, BRIEF_TOOL, APPROVED_TOOL]
APPROVED = {"krish": Path("taste/APPROVED.md"), "calvin": Path("taste/calvin/APPROVED.md")}
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@server.list_tools()
async def list_tools() -> list[Tool]:
    return TOOLS


def repo_root() -> Path:
    """The music-watcher checkout: TRACKCARD_REPO if set, else the checkout this package runs from."""
    root = Path(os.environ.get("TRACKCARD_REPO") or Path(__file__).resolve().parents[2]).resolve()
    if not (root / "taste" / "APPROVED.md").is_file():
        raise TrackcardError("No music-watcher checkout found. Set TRACKCARD_REPO to one.")
    return root


def _inside(root: Path, rel: Path) -> Path:
    path = (root / rel).resolve()
    if not path.is_relative_to(root):
        raise TrackcardError("That path is outside the repository.")
    return path


def read_brief(args: dict[str, Any]) -> str:
    project = str(args.get("project") or "")
    if not SLUG.match(project):
        raise TrackcardError("read_brief needs a project slug: lowercase letters, digits and hyphens.")
    root = repo_root()
    folder = Path("engine/productions") / project
    _inside(root, folder)
    md = _inside(root, folder / "BRIEF.md")
    if not md.is_file():
        raise TrackcardError(f"No brief for '{project}' yet (engine/productions/{project}/BRIEF.md).")
    text = md.read_text(encoding="utf-8")
    if args.get("include_json"):
        js = _inside(root, folder / "brief.json")
        text += "\n\n```json\n" + (js.read_text(encoding="utf-8") if js.is_file() else "{}") + "\n```\n"
    return text


def read_approved(args: dict[str, Any]) -> str:
    brain = args.get("brain")
    if brain not in APPROVED:
        raise TrackcardError("read_approved needs brain 'krish' or 'calvin'.")
    path = _inside(repo_root(), APPROVED[brain])
    return f"Brain: {brain} ({APPROVED[brain].as_posix()})\n\n" + path.read_text(encoding="utf-8")


def analyze_track(args: dict[str, Any]) -> str:
    from .card import to_json, to_markdown, write_card
    from .pipeline import analyze

    path = args.get("path")
    if not path:
        raise TrackcardError("analyze_track needs a 'path' to a WAV file.")
    card = analyze(path, sections_mode=args.get("sections", "auto"), stems=args.get("stems", True),
                   bpm=args.get("bpm"), key=args.get("key"))
    text = to_markdown(card)
    if args.get("save", True):
        write_card(card, Path(path), None, args.get("include_json", False))
    if args.get("include_json"):
        text += "\n\n```json\n" + to_json(card) + "\n```\n"
    return text


HANDLERS = {TOOL.name: analyze_track, BRIEF_TOOL.name: read_brief, APPROVED_TOOL.name: read_approved}


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    handler = HANDLERS.get(name)
    if handler is None:
        known = ", ".join(t.name for t in TOOLS)
        return [TextContent(type="text", text=f"Error: unknown tool '{name}'. The tools are {known}.")]
    try:
        text = await asyncio.to_thread(handler, arguments or {})
    except TrackcardError as exc:
        text = f"Error: {exc}"
    except Exception as exc:
        log.exception("%s failed", name)
        text = f"Error: unexpected {type(exc).__name__}: {exc}"
    return [TextContent(type="text", text=text)]


async def _main() -> None:
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def run() -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(_main())
