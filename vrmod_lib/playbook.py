"""Compact targeted lookup helpers across design benchmarks, playbook, vrframework guides, and controls docs."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from .paths import (
    REPO_ROOT,
    controls_skill_dir,
    design_benchmarks_dir,
    playbook_root,
    python_exe,
    vrframework_guides_dir,
)

_FAIL_ID_RE = re.compile(r"\b(FAIL-[A-Z0-9]+-\d+)\b")
_PATTERN_ID_RE = re.compile(r"\b([A-Z]{2,5}-\d{3})\b")
_DESIGN_CARD_HEADING_RE = re.compile(r"^##\s+((?:DESIGN-\d{3})|(?:FP-\d{2}))\s*:\s*(.+?)\s*$")
_DESIGN_FIELD_RE = re.compile(
    r"^\s*(?:-\s*)?(?:\*\*([^*]+?):\*\*|([A-Za-z][A-Za-z0-9 /&\-]+?):)\s*(.*)$"
)
_DESIGN_TERM_RE = re.compile(r"[a-z0-9]+(?:[.\-_][a-z0-9]+)*")


def _normalize_phrase(text: str) -> str:
    return re.sub(r"[\s\-_]+", " ", text.lower()).strip()


def _has_whole_phrase(phrase: str, haystack: str) -> bool:
    if not phrase or not haystack:
        return False
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", haystack))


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


def _design_query_terms(text: str) -> list[str]:
    return [tok for tok in _DESIGN_TERM_RE.findall(text.lower()) if tok]


def _clean_md_inline(text: str) -> str:
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    cleaned = re.sub(r"\*([^*]+)\*", r"\1", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def load_design_cards(root: Path | None = None) -> list[dict[str, Any]]:
    """Parse all DESIGN-### benchmark cards and FP-## first-principle cards."""
    base = root if root is not None else design_benchmarks_dir()
    if not base.is_dir():
        return []
    cards: list[dict[str, Any]] = []
    md_files = sorted(p for p in base.glob("*.md") if p.name.upper() != "INDEX.MD")

    for md_file in md_files:
        rel = str(md_file.relative_to(REPO_ROOT))
        lines = md_file.read_text(encoding="utf-8", errors="replace").splitlines()
        headings: list[tuple[int, str, str]] = []
        for idx, line in enumerate(lines, start=1):
            m = _DESIGN_CARD_HEADING_RE.match(line.strip())
            if m:
                headings.append((idx, m.group(1), m.group(2).strip()))

        for h_pos, (start_line, card_id, title) in enumerate(headings):
            next_start = headings[h_pos + 1][0] if h_pos + 1 < len(headings) else len(lines) + 1
            end_line = next_start - 1
            while end_line > start_line and not lines[end_line - 1].strip():
                end_line -= 1

            fields: dict[str, list[str]] = {}
            current_field: str | None = None
            raw_body_lines: list[str] = []

            for line_no in range(start_line + 1, end_line + 1):
                raw_line = lines[line_no - 1]
                stripped = raw_line.strip()
                if not stripped:
                    continue
                raw_body_lines.append(stripped)
                fm = _DESIGN_FIELD_RE.match(raw_line)
                if fm and not raw_line.startswith("  "):
                    key = (fm.group(1) or fm.group(2) or "").strip().lower()
                    val = (fm.group(3) or "").strip()
                    current_field = key
                    fields.setdefault(key, [])
                    if val:
                        fields[key].append(val)
                elif current_field is not None:
                    sub = stripped.lstrip("-").strip()
                    if sub:
                        fields[current_field].append(sub)

            def _field_text(*prefixes: str) -> str:
                for k, vals in fields.items():
                    if any(k.startswith(p) for p in prefixes):
                        return " ".join(vals).strip()
                return ""

            keywords = _field_text("keywords")
            benchmarks = _clean_md_inline(_field_text("benchmarks"))
            core_pattern = _clean_md_inline(
                _field_text(
                    "core vr pattern",
                    "decision axes",
                    "axes",
                    "decision rule",
                    "rule",
                    "decision gate",
                    "conservation law",
                    "compensation",
                    "derivation protocol",
                    "protocol",
                    "principle",
                )
            )
            when_to_use = _clean_md_inline(_field_text("when to use"))
            pitfalls = _clean_md_inline(_field_text("flat-to-vr pitfalls"))
            related = _field_text("related rules")
            snippet = core_pattern if len(core_pattern) <= 220 else core_pattern[:217] + "..."

            cards.append(
                {
                    "id": card_id,
                    "kind": "principle" if card_id.startswith("FP-") else "benchmark",
                    "title": title,
                    "file": rel,
                    "line": start_line,
                    "end_line": end_line,
                    "keywords": keywords,
                    "benchmarks": benchmarks,
                    "core_pattern": core_pattern,
                    "when_to_use": when_to_use,
                    "pitfalls": pitfalls,
                    "related": related,
                    "body": " ".join(raw_body_lines),
                    "snippet": snippet,
                }
            )
    return cards


def _match_term(term: str, haystack: str) -> tuple[bool, bool]:
    """Return (matched, is_exact_boundary) for a lowercase English term in a lowercase haystack."""
    if not term or not haystack:
        return False, False
    variants = [term]
    if "-" in term:
        variants.append(term.replace("-", " "))
    for var in variants:
        if var in haystack:
            exact = bool(re.search(rf"(?<![a-z0-9]){re.escape(var)}(?![a-z0-9])", haystack))
            return True, exact
    return False, False


def _search_design_benchmarks(query: str, limit: int) -> list[dict[str, Any]]:
    cards = load_design_cards()
    raw_low = query.strip().lower()
    raw_norm = _normalize_phrase(raw_low)
    terms = _design_query_terms(raw_low)
    if not terms:
        return []

    scored: list[tuple[int, int, int, str, dict[str, Any]]] = []
    for card in cards:
        cid_low = card["id"].lower()
        title_low = card["title"].lower()
        title_norm = _normalize_phrase(title_low)
        kw_low = card["keywords"].lower()
        kw_norm_full = _normalize_phrase(kw_low)
        kw_items = [k.strip() for k in re.split(r"[,;/]", kw_low) if k.strip()]
        kw_items_norm = [_normalize_phrase(k) for k in kw_items]
        bm_low = card["benchmarks"].lower()
        bm_norm = _normalize_phrase(bm_low)
        core_low = f"{card['core_pattern']} {card['when_to_use']}".lower()
        core_norm = _normalize_phrase(core_low)
        pit_low = card["pitfalls"].lower()

        score = 0
        matched_terms = 0

        if raw_low == cid_low:
            score += 120
        elif len(raw_norm) >= 2:
            if _has_whole_phrase(raw_norm, title_norm):
                score += 40
            if raw_low in kw_items or raw_norm in kw_items_norm:
                score += 48
            elif _has_whole_phrase(raw_norm, kw_norm_full):
                score += 34
            if _has_whole_phrase(raw_norm, bm_norm):
                score += 34
            elif _has_whole_phrase(raw_norm, core_norm):
                score += 12

        # Multi-word English compound-phrase boost (e.g., "carry body", "remote drone",
        # "optical zoom", "helmet visor", "dialogue choice", "laser designator", "camera takeover")
        if len(terms) >= 2:
            matched_phrases = [
                kw_norm
                for kw_norm in kw_items_norm
                if " " in kw_norm and _has_whole_phrase(kw_norm, raw_norm)
            ]
            maximal_phrases = [
                p
                for p in dict.fromkeys(matched_phrases)
                if not any(other != p and _has_whole_phrase(p, other) for other in matched_phrases)
            ]
            for phrase in maximal_phrases:
                if phrase != raw_norm:
                    score += 36

        for term in terms:
            term_norm = _normalize_phrase(term)
            term_hit = False
            if term == cid_low or (term in cid_low and len(term) >= 4):
                score += 60
                term_hit = True

            hit, exact = _match_term(term, title_low)
            if hit:
                score += 22 + (6 if exact else 0)
                term_hit = True

            if term in kw_items or term_norm in kw_items_norm:
                score += 24
                term_hit = True
            else:
                hit, exact = _match_term(term, kw_low)
                if hit:
                    score += 16 + (4 if exact else 0)
                    term_hit = True

            hit, exact = _match_term(term, bm_low)
            if hit:
                score += 16 + (4 if exact else 0)
                term_hit = True

            hit, _ = _match_term(term, core_low)
            if hit:
                score += 6
                term_hit = True
            else:
                hit_p, _ = _match_term(term, pit_low)
                if hit_p:
                    score += 3
                    term_hit = True

            if term_hit:
                matched_terms += 1

        if score <= 0:
            continue
        if len(terms) >= 2 and matched_terms == len(terms):
            score += 30

        kind_order = 0 if card["kind"] == "benchmark" else 1
        scored.append(
            (
                -score,
                -matched_terms,
                kind_order,
                card["id"],
                {
                    "id": card["id"],
                    "kind": card["kind"],
                    "title": card["title"],
                    "file": card["file"],
                    "line": card["line"],
                    "end_line": card["end_line"],
                    "score": score,
                    "benchmarks": card["benchmarks"],
                    "snippet": card["snippet"],
                },
            )
        )

    scored.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
    return [item[4] for item in scored[:limit]]


def _list_first_principles() -> list[dict[str, Any]]:
    return [
        {
            "id": c["id"],
            "kind": c["kind"],
            "title": c["title"],
            "file": c["file"],
            "line": c["line"],
            "end_line": c["end_line"],
            "benchmarks": c["benchmarks"],
            "snippet": c["snippet"],
        }
        for c in load_design_cards()
        if c["kind"] == "principle"
    ]


def lookup_playbook(
    symptom: str | None = None,
    pattern: str | None = None,
    engine: str | None = None,
    api: str | None = None,
    guide: str | None = None,
    controls: str | None = None,
    design: str | None = None,
    principles: bool = False,
    limit: int = 15,
) -> dict[str, Any]:
    """Run compact targeted lookups across design benchmarks, playbook, vrframework guides, and controls docs."""
    docs = playbook_root() / "docs"
    result: dict[str, Any] = {}
    if principles:
        fp_path = design_benchmarks_dir() / "FIRST_PRINCIPLES.md"
        result["principles"] = {
            "file": str(fp_path.relative_to(REPO_ROOT)),
            "items": _list_first_principles(),
        }
    if design:
        fp_path = design_benchmarks_dir() / "FIRST_PRINCIPLES.md"
        matches = _search_design_benchmarks(design, limit)
        has_non_ascii = any(ord(ch) > 127 for ch in design)
        top_score = matches[0]["score"] if matches else 0
        design_entry: dict[str, Any] = {
            "query": design,
            "first_principles_file": str(fp_path.relative_to(REPO_ROOT)),
            "matches": matches,
        }
        if has_non_ascii and top_score < 24:
            design_entry["hint"] = (
                "Knowledge base and `vrmod.py lookup --design` are English-only; "
                "translate non-English concepts to English keywords before querying "
                "(e.g., 'rover cockpit', 'helmet visor', 'remote drone')."
            )
        result["design"] = design_entry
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
    if "principles" in result:
        pr = result["principles"]
        items = pr["items"]
        lines.append(f"=== Tier-0 Always-Read VR First Principles ({len(items)} principle(s)) ===")
        lines.append(f"Source: {pr['file']}")
        for h in items:
            lines.append(f"  {h['file']}:{h['line']}-{h['end_line']} [{h['id']}] {h['title']}")
            if h.get("benchmarks"):
                lines.append(f"    Benchmarks: {h['benchmarks']}")
            if h.get("snippet"):
                lines.append(f"    Model: {h['snippet']}")

    if "design" in result:
        ds = result["design"]
        matches = ds["matches"]
        fp_items = _list_first_principles()
        fp_range = f"{fp_items[0]['id']}..{fp_items[-1]['id']}" if fp_items else "FP-01..FP-09"
        lines.append(f"=== Design benchmark lookup: {ds['query']!r} ===")
        lines.append(
            f"Tier-0 Always-Read Compass: {ds['first_principles_file']} ({fp_range}; use --principles)"
        )
        if ds.get("hint"):
            lines.append(f"Hint: {ds['hint']}")
        lines.append(f".agents/skills/vr-game-design/benchmarks ({len(matches)} hit(s)):")
        for h in matches:
            lines.append(
                f"  {h['file']}:{h['line']}-{h['end_line']} [{h['id']}] {h['title']} (score {h['score']})"
            )
            if h.get("benchmarks"):
                lines.append(f"    Benchmarks: {h['benchmarks']}")
            if h.get("snippet"):
                lines.append(f"    Pattern: {h['snippet']}")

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
        else "No query provided. Use --design, --principles, --controls, --symptom, --pattern, --engine, --api, or --guide."
    )
