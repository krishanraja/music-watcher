import asyncio

import soundfile as sf
from click.testing import CliRunner

from synth import SR, three_part_track
from trackcard.cli import main


def _wav(tmp_path):
    y, _ = three_part_track()
    p = tmp_path / "aba.wav"
    sf.write(p, y, SR)
    return p


def test_cli_writes_card_and_json(tmp_path):
    p = _wav(tmp_path)
    r = CliRunner().invoke(main, ["analyze", str(p), "--json", "--no-stems"])
    assert r.exit_code == 0, r.output
    assert (tmp_path / "aba.trackcard.md").exists()
    assert (tmp_path / "aba.trackcard.json").exists()
    assert "wrote" in r.output and "note:" in r.output  # fallbacks are printed, not hidden


def test_cli_clear_error_on_missing_file(tmp_path):
    r = CliRunner().invoke(main, ["analyze", str(tmp_path / "missing.wav")])
    assert r.exit_code == 1
    assert "trackcard: error: File not found" in r.output


def test_mcp_lists_tools_and_returns_card(tmp_path):
    from mcp.types import CallToolRequest, CallToolRequestParams, ListToolsRequest

    from trackcard.mcp_server import server

    p = _wav(tmp_path)

    async def go():
        lt = await server.request_handlers[ListToolsRequest](ListToolsRequest(method="tools/list"))
        tools = lt.root.tools
        ct = await server.request_handlers[CallToolRequest](
            CallToolRequest(method="tools/call", params=CallToolRequestParams(
                name="analyze_track", arguments={"path": str(p), "stems": False, "save": False}))
        )
        return tools, ct.root.content[0].text

    tools, text = asyncio.run(go())
    assert [t.name for t in tools] == ["analyze_track", "read_brief", "read_approved",
                                       "read_production_context", "prepare_production_plan"]
    assert text.startswith("# Track card: aba.wav") and "## 6. Splice brief" in text


def test_mcp_error_is_reported_as_text(tmp_path):
    from trackcard.mcp_server import call_tool

    out = asyncio.run(call_tool("analyze_track", {"path": str(tmp_path / "nope.wav")}))
    assert out[0].text.startswith("Error: File not found")


def test_cli_overrides_show_in_card_and_json(tmp_path):
    import json

    p = _wav(tmp_path)
    r = CliRunner().invoke(main, ["analyze", str(p), "--no-stems", "--json", "--bpm", "124", "--key", "Dm"])
    assert r.exit_code == 0, r.output
    md = (tmp_path / "aba.trackcard.md").read_text()
    assert "**124** (set by the producer; trackcard measured 124" in md
    assert "**D minor**, Camelot **7A** (set by the producer; trackcard measured A minor (8A))" in md
    d = json.loads((tmp_path / "aba.trackcard.json").read_text())
    assert d["bpm_source"] == "producer" and d["key_source"] == "producer" and d["camelot"] == "7A"


def test_cli_rejects_bad_key_and_bpm(tmp_path):
    p = _wav(tmp_path)
    r = CliRunner().invoke(main, ["analyze", str(p), "--no-stems", "--key", "Dorian"])
    assert r.exit_code == 1 and "Use forms like" in r.output
    r = CliRunner().invoke(main, ["analyze", str(p), "--no-stems", "--bpm", "900"])
    assert r.exit_code == 1 and "out of range" in r.output


def test_mcp_accepts_overrides(tmp_path):
    from trackcard.mcp_server import call_tool

    p = _wav(tmp_path)
    out = asyncio.run(call_tool("analyze_track", {"path": str(p), "stems": False, "save": False, "bpm": 124, "key": "7A"}))
    assert "set by the producer" in out[0].text and "D minor" in out[0].text


def _repo(tmp_path, monkeypatch):
    root = tmp_path / "mw"
    (root / "taste" / "calvin").mkdir(parents=True)
    (root / "taste" / "APPROVED.md").write_text("# Krish rules\n")
    (root / "taste" / "calvin" / "APPROVED.md").write_text("# Calvin rules\n")
    brief = root / "engine" / "productions" / "closure"
    brief.mkdir(parents=True)
    (brief / "BRIEF.md").write_text("# Closure brief\n")
    (brief / "brief.json").write_text('{"project": "closure"}')
    (tmp_path / "secret.md").write_text("outside")
    monkeypatch.setenv("TRACKCARD_REPO", str(root))
    return root


def test_mcp_read_brief(tmp_path, monkeypatch):
    from trackcard.mcp_server import call_tool

    _repo(tmp_path, monkeypatch)
    text = asyncio.run(call_tool("read_brief", {"project": "closure"}))[0].text
    assert text.startswith("# Closure brief") and "brief.json" not in text and "```json" not in text
    text = asyncio.run(call_tool("read_brief", {"project": "closure", "include_json": True}))[0].text
    assert '{"project": "closure"}' in text
    assert asyncio.run(call_tool("read_brief", {"project": "nope"}))[0].text.startswith("Error: No brief for 'nope'")


def test_mcp_read_approved_keeps_each_brain_labelled(tmp_path, monkeypatch):
    from trackcard.mcp_server import call_tool

    _repo(tmp_path, monkeypatch)
    krish = asyncio.run(call_tool("read_approved", {"brain": "krish"}))[0].text
    calvin = asyncio.run(call_tool("read_approved", {"brain": "calvin"}))[0].text
    assert krish.startswith("Brain: krish (taste/APPROVED.md)") and "Krish rules" in krish and "Calvin" not in krish
    assert calvin.startswith("Brain: calvin (taste/calvin/APPROVED.md)") and "Calvin rules" in calvin
    assert asyncio.run(call_tool("read_approved", {"brain": "both"}))[0].text.startswith("Error:")


def test_mcp_read_tools_refuse_paths_outside_the_repo(tmp_path, monkeypatch):
    from trackcard.mcp_server import call_tool

    root = _repo(tmp_path, monkeypatch)
    for project in ("../../../secret", "../..", "/etc/passwd", "closure/../../x", ""):
        out = asyncio.run(call_tool("read_brief", {"project": project}))[0].text
        assert out.startswith("Error: read_brief needs a project slug"), project
    assert "outside" not in asyncio.run(call_tool("read_brief", {"project": "secret"}))[0].text
    (root / "engine" / "productions" / "linked").symlink_to(tmp_path, target_is_directory=True)
    out = asyncio.run(call_tool("read_brief", {"project": "linked"}))[0].text
    assert out == "Error: That path is outside the repository."
    (tmp_path / "secret.md").write_text("outside the checkout", encoding="utf-8")
    md = root / "engine" / "productions" / "closure" / "BRIEF.md"
    md.unlink()
    md.symlink_to(tmp_path / "secret.md")
    out = asyncio.run(call_tool("read_brief", {"project": "closure"}))[0].text
    assert out == "Error: That path is outside the repository."
    md.unlink()
    md.write_text("# Closure brief\n", encoding="utf-8")
    js = root / "engine" / "productions" / "closure" / "brief.json"
    if js.exists() or js.is_symlink():
        js.unlink()
    js.symlink_to(tmp_path / "secret.md")
    out = asyncio.run(call_tool("read_brief", {"project": "closure", "include_json": True}))[0].text
    assert out == "Error: That path is outside the repository."


def test_mcp_unknown_tool_names_every_tool():
    from trackcard.mcp_server import call_tool

    out = asyncio.run(call_tool("write_brief", {}))[0].text
    assert out == ("Error: unknown tool 'write_brief'. The tools are analyze_track, read_brief, read_approved, "
                   "read_production_context, prepare_production_plan.")


def test_mcp_read_approved_from_this_checkout(monkeypatch):
    from trackcard.mcp_server import call_tool

    monkeypatch.delenv("TRACKCARD_REPO", raising=False)
    out = asyncio.run(call_tool("read_approved", {"brain": "krish"}))[0].text
    assert out.startswith("Brain: krish (taste/APPROVED.md)")
