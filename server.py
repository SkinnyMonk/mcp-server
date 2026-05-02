"""EAG v3 MCP demo: web search, notes CRUD, Prefab dashboard."""
from __future__ import annotations

import datetime
import json
import pathlib
from typing import Literal

import httpx
from fastmcp import FastMCP
from prefab_ui.app import PrefabApp
from prefab_ui.components import Card, CardContent, Grid, Heading, Text
from prefab_ui.components.control_flow import ForEach

mcp = FastMCP("eag-mcp-demo")
NOTES = pathlib.Path(__file__).parent / "notes.json"


def _load_notes() -> dict[str, str]:
    if not NOTES.exists():
        return {}
    raw = NOTES.read_text().strip()
    return json.loads(raw) if raw else {}


def _save_notes(data: dict[str, str]) -> None:
    NOTES.write_text(json.dumps(data, indent=2))


@mcp.tool
def web_search(query: str) -> str:
    """Search the web via DuckDuckGo Instant Answer API.

    Returns a plain-text block with the abstract, source URL, and top
    related topics. Best for well-known entities (companies, people,
    places). Returns 'no results' if the query has no instant answer.
    """
    resp = httpx.get(
        "https://api.duckduckgo.com/",
        params={"q": query, "format": "json", "no_html": 1},
        timeout=10.0,
    )
    resp.raise_for_status()
    data = resp.json()

    heading = data.get("Heading") or ""
    abstract = data.get("AbstractText") or ""
    url = data.get("AbstractURL") or ""
    related = data.get("RelatedTopics") or []

    if not (heading or abstract or related):
        return f"No instant answer for {query!r}. Try a more specific or well-known entity."

    lines: list[str] = []
    if heading:
        lines.append(f"# {heading}")
    if abstract:
        lines.append(abstract)
    if url:
        lines.append(f"Source: {url}")
    if related:
        lines.append("\nRelated:")
        for item in related[:5]:
            text = item.get("Text") or ""
            if text:
                lines.append(f"- {text}")
    return "\n".join(lines)


@mcp.tool
def notes_file(
    action: Literal["create", "read", "update", "delete", "list"],
    key: str = "",
    content: str = "",
) -> str:
    """CRUD on local notes.json.

    Actions:
      1. create - add a new note:    action='create', key='foo', content='...'
      2. read   - fetch one note:    action='read',   key='foo'
      3. update - replace existing:  action='update', key='foo', content='...'
      4. delete - remove a note:     action='delete', key='foo'
      5. list   - list all keys:     action='list'
    """
    notes = _load_notes()

    if action == "list":
        return ", ".join(sorted(notes.keys())) if notes else "(no notes yet)"

    if not key:
        return f"error: action {action!r} requires a key"

    if action == "create":
        if key in notes:
            return f"error: {key!r} already exists; use action='update' to replace"
        if not content:
            return "error: 'create' requires content"
        notes[key] = content
        _save_notes(notes)
        return f"saved {key}"

    if action == "read":
        if key not in notes:
            return f"error: {key!r} not found"
        return notes[key]

    if action == "update":
        if key not in notes:
            return f"error: {key!r} not found; use action='create' to add"
        if not content:
            return "error: 'update' requires content"
        notes[key] = content
        _save_notes(notes)
        return f"updated {key}"

    if action == "delete":
        if key not in notes:
            return f"error: {key!r} not found"
        del notes[key]
        _save_notes(notes)
        return f"deleted {key}"

    return f"error: unknown action {action!r}"


@mcp.tool(app=True)
def show_dashboard() -> PrefabApp:
    """Render saved notes as a Prefab card grid.

    Call this AFTER saving notes via `notes_file` to display them visually
    to the user. Reads notes.json fresh on each call.
    """
    notes = _load_notes()
    items = [{"key": k, "body": v[:400]} for k, v in sorted(notes.items())]

    if NOTES.exists():
        ts = datetime.datetime.fromtimestamp(NOTES.stat().st_mtime)
        last_updated = ts.strftime("%Y-%m-%d %H:%M")
    else:
        last_updated = "never"

    state = {
        "notes": items,
        "count": len(items),
        "last_updated": last_updated,
    }

    with PrefabApp(state=state, css_class="p-6") as app:
        Heading("My Notes")
        Text("{{ count }} note(s) - last updated {{ last_updated }}")
        if items:
            with Grid(columns={"default": 1, "md": 2}, gap=4):
                with ForEach("notes"):
                    with Card():
                        with CardContent():
                            Heading("{{ key }}")
                            Text("{{ body }}")
        else:
            with Card():
                with CardContent():
                    Text("No notes yet - call notes_file('create', ...) first.")
    return app


if __name__ == "__main__":
    mcp.run()
