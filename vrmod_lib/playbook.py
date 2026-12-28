"""Compact targeted lookup helpers across playbook, vrframework guides, and controls docs."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from .paths import REPO_ROOT, controls_skill_dir, playbook_root, python_exe, vrframework_guides_dir

_FAIL_ID_RE = re.compile(r"\b(FAIL-[A-Z0-9]+-\d+)\b")
_PATTERN_ID_RE = re.compile(r"\b([A-Z]{2,5}-\d{3})\b")


def _tokens(text: str) -> list[str]:
    return [tok for tok in re.findall(r"[a-z0-9_.\-]+", text.lower()) if tok]


def _search_failure_atlas(doc_path: Path, query_tokens: list[str], limit: int) -> list[dict[str, Any]]:
    if not doc_path.is_file():
        return []
    lines = doc_path.read_text(encoding="utf-8", errors="replace").splitlines()
    hits: list[dict[str, Any]] = []
    current_id = ""
    current_heading = ""
    seen_sections: set[tuple[int, str]] = set()

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("#"):
            current_heading = stripped.lstrip("#").strip()
            m = _FAIL_ID_RE.search(current_heading)
            current_id = m.group(1) if m else ""
        low = stripped.lower()
        if all(tok in low for tok in query_tokens):
            m = _FAIL_ID_RE.search(stripped)
            hit_id = m.group(1) if m else current_id
            key = (idx, hit_id)
            if key in seen_sections:
                continue
            seen_sections.add(key)
            snippet = stripped if len(stripped) <= 220 else stripped[:217] + "..."
            hits.append(
                {
                    "file": str(doc_path.relative_to(playbook_root().parent.parent)),
                    "line": idx,
                    "id": hit_id or None,
                    "heading": current_heading or None,
                    "snippet": snippet,
                }
            )
            if len(hits) >= limit:
                break
    return hits


def _search_symptom_index(doc_path: Path, query_tokens: list[str], limit: int) -> list[dict[str, Any]]:
    if not doc_path.is_file():
        return []
    lines = doc_path.read_text(encoding="utf-8", errors="replace").splitlines()
    hits: list[dict[str, Any]] = []
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped.startswith("|") or stripped.startswith("| ---"):
            continue
        low = stripped.lower()
        if all(tok in low for tok in query_tokens):
            snippet = stripped if len(stripped) <= 220 else stripped[:217] + "..."
            hits.append(
                {
                    "file": str(doc_path.relative_to(playbook_root().parent.parent)),
                    "line": idx,
                    "snippet": snippet,
                }
            )
            if len(hits) >= limit:
                break
    return hits


def _search_pattern_catalog(doc_path: Path, query_tokens: list[str], limit: int) -> list[dict[str, Any]]:
    if not doc_path.is_file():
        return []
    lines = doc_path.read_text(encoding="utf-8", errors="replace").splitlines()
    hits: list[dict[str, Any]] = []
    current_heading = ""
    current_id = ""
    seen_lines: set[int] = set()

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("#"):
            current_heading = stripped.lstrip("#").strip()
            m = _PATTERN_ID_RE.search(current_heading)
            current_id = m.group(1) if m else ""
            if all(tok in current_heading.lower() for tok in query_tokens):
                seen_lines.add(idx)
                hits.append(
                    {
                        "file": str(doc_path.relative_to(playbook_root().parent.parent)),
                        "line": idx,
                        "id": current_id or None,
                        "heading": current_heading,
                        "snippet": current_heading,
                    }
                )
                if len(hits) >= limit:
                    return hits

    if len(hits) < limit:
        current_heading = ""
        current_id = ""
        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                current_heading = stripped.lstrip("#").strip()
                m = _PATTERN_ID_RE.search(current_heading)
                current_id = m.group(1) if m else ""
                continue
            if idx in seen_lines or not stripped:
                continue
            if all(tok in stripped.lower() for tok in query_tokens):
                snippet = stripped if len(stripped) <= 220 else stripped[:217] + "..."
                hits.append(
                    {
                        "file": str(doc_path.relative_to(playbook_root().parent.parent)),
                        "line": idx,
                        "id": current_id or None,
                        "heading": current_heading or None,
                        "snippet": snippet,
                    }
                )
                if len(hits) >= limit:
                    break
    return hits


def _query_prior_art(engine: str | None, api: str | None, limit: int) -> dict[str, Any]:
    script = playbook_root() / "tools" / "prior_art.py"
    if not script.is_file():
        return {"error": f"prior_art.py missing: {script}", "matches": []}
    terms = [t for t in (engine, api) if t]
    cmd = [str(python_exe()), str(script), *terms, "--limit", str(limit), "--json"]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(playbook_root()))
    if proc.returncode not in (0, 1):
        return {"error": proc.stderr.strip() or proc.stdout.strip(), "matches": []}
    try:
        matches = json.loads(proc.stdout) if proc.stdout.strip() else []
    except json.JSONDecodeError as exc:
        return {"error": f"Could not parse prior_art JSON: {exc}", "matches": []}
    compact = [
        {
            "id": m.get("id"),
            "display_name": m.get("display_name"),
            "section": m.get("section"),
            "engine": m.get("engine"),
            "api": m.get("api"),
            "score": m.get("score"),
            "upstream_url": m.get("upstream_url"),
            "chapter": m.get("chapter"),
        }
        for m in matches[:limit]
    ]
    return {"query": " ".join(terms), "matches": compact}


def _search_markdown_tree(root: Path, query_tokens: list[str], limit: int) -> list[dict[str, Any]]:
    """Search a directory of Markdown files, returning heading matches first then body hits."""
    if not root.is_dir():
        return []
    md_files = sorted(root.rglob("*.md"))
    hits: list[dict[str, Any]] = []
    seen: set[tuple[Path, int]] = set()

    # Pass 1: heading matches (plus filename match)
    for md_file in md_files:
        rel = str(md_file.relative_to(REPO_ROOT))
        fname_low = md_file.name.lower()
        lines = md_file.read_text(encoding="utf-8", errors="replace").splitlines()
        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped.startswith("#"):
                continue
            heading = stripped.lstrip("#").strip()
            combined = f"{fname_low} {heading.lower()}"
            if all(tok in combined for tok in query_tokens):
                seen.add((md_file, idx))
                hits.append(
                    {
                        "file": rel,
                        "line": idx,
                        "heading": heading,
                        "snippet": heading,
                    }
                )
                if len(hits) >= limit:
                    return hits

    # Pass 2: body line matches mapped to their owning heading
    for md_file in md_files:
        rel = str(md_file.relative_to(REPO_ROOT))
        lines = md_file.read_text(encoding="utf-8", errors="replace").splitlines()
        current_heading = md_file.stem
        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                current_heading = stripped.lstrip("#").strip()
                continue
            if not stripped or (md_file, idx) in seen:
                continue
            if all(tok in stripped.lower() for tok in query_tokens):
                snippet = stripped if len(stripped) <= 220 else stripped[:217] + "..."
                hits.append(
                    {
                        "file": rel,
                        "line": idx,
                        "heading": current_heading,
                        "snippet": snippet,
                    }
                )
                if len(hits) >= limit:
                    return hits
    return hits


def lookup_playbook(
    symptom: str | None = None,
    pattern: str | None = None,
    engine: str | None = None,
    api: str | None = None,
    guide: str | None = None,
    controls: str | None = None,
    limit: int = 15,
) -> dict[str, Any]:
    """Run compact targeted lookups across playbook, vrframework guides, and controls docs."""
    docs = playbook_root() / "docs"
    result: dict[str, Any] = {}
    if symptom:
        toks = _tokens(symptom)
        result["symptom"] = {
            "query": symptom,
            "failure_atlas": _search_failure_atlas(docs / "failure-atlas.md", toks, limit),
            "symptom_index": _search_symptom_index(docs / "symptom-index.md", toks, limit),
        }
    if pattern:
        toks = _tokens(pattern)
        result["pattern"] = {
            "query": pattern,
            "matches": _search_pattern_catalog(docs / "pattern-catalog.md", toks, limit),
        }
    if engine or api:
        result["prior_art"] = _query_prior_art(engine, api, limit)
    if guide:
        toks = _tokens(guide)
        result["guide"] = {
            "query": guide,
            "matches": _search_markdown_tree(vrframework_guides_dir(), toks, limit),
        }
    if controls:
        toks = _tokens(controls)
        result["controls"] = {
            "query": controls,
            "matches": _search_markdown_tree(controls_skill_dir(), toks, limit),
        }
    return result


def format_lookup_text(result: dict[str, Any]) -> str:
    lines: list[str] = []
    if "symptom" in result:
        sym = result["symptom"]
        lines.append(f"=== Symptom lookup: {sym['query']!r} ===")
        atlas = sym["failure_atlas"]
        lines.append(f"failure-atlas.md ({len(atlas)} hit(s)):")
        for h in atlas:
            tag = f" [{h['id']}]" if h.get("id") else ""
            lines.append(f"  {h['file']}:{h['line']}{tag}  {h['snippet']}")
        sidx = sym["symptom_index"]
        lines.append(f"symptom-index.md ({len(sidx)} hit(s)):")
        for h in sidx:
            lines.append(f"  {h['file']}:{h['line']}  {h['snippet']}")

    if "pattern" in result:
        pat = result["pattern"]
        lines.append(f"=== Pattern lookup: {pat['query']!r} ===")
        matches = pat["matches"]
        lines.append(f"pattern-catalog.md ({len(matches)} hit(s)):")
        for h in matches:
            tag = f" [{h['id']}]" if h.get("id") else ""
            heading = f" ({h['heading']})" if h.get("heading") and h["heading"] != h["snippet"] else ""
            lines.append(f"  {h['file']}:{h['line']}{tag}{heading}  {h['snippet']}")

    if "prior_art" in result:
        pa = result["prior_art"]
        lines.append(f"=== Prior art lookup: {pa.get('query', '')!r} ===")
        if pa.get("error"):
            lines.append(f"  ERROR: {pa['error']}")
        else:
            matches = pa["matches"]
            lines.append(f"sources.yml ({len(matches)} hit(s)):")
            for m in matches:
                name = m.get("display_name") or m.get("id")
                extra = f" | {m['upstream_url']}" if m.get("upstream_url") and m["upstream_url"] not in ("internal", "unknown") else ""
                ch = f" | ch {int(m['chapter']):02d}" if m.get("chapter") is not None else ""
                lines.append(
                    f"  [{m.get('section')}] {name} ({m.get('engine') or '-'} | {m.get('api') or '-'}, score {m.get('score')}){ch}{extra}"
                )

    if "guide" in result:
        gd = result["guide"]
        lines.append(f"=== vrframework guide lookup: {gd['query']!r} ===")
        matches = gd["matches"]
        lines.append(f"vendor/vrframework/guides ({len(matches)} hit(s)):")
        for h in matches:
            heading = f" ({h['heading']})" if h.get("heading") and h["heading"] != h["snippet"] else ""
            lines.append(f"  {h['file']}:{h['line']}{heading}  {h['snippet']}")

    if "controls" in result:
        ct = result["controls"]
        lines.append(f"=== Controls & comfort lookup: {ct['query']!r} ===")
        matches = ct["matches"]
        lines.append(f".agents/skills/vr-controls-design ({len(matches)} hit(s)):")
        for h in matches:
            heading = f" ({h['heading']})" if h.get("heading") and h["heading"] != h["snippet"] else ""
            lines.append(f"  {h['file']}:{h['line']}{heading}  {h['snippet']}")

    return (
        "\n".join(lines)
        if lines
        else "No query provided. Use --symptom, --pattern, --engine, --api, --guide, or --controls."
    )
