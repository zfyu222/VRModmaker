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
_WORD_TOKEN_RE = re.compile(r"[a-z0-9]+")
_GENERIC_MODIFIER_WORDS = frozenset(
    {
        "fast",
        "slow",
        "dual",
        "floating",
        "heavy",
        "light",
        "quick",
        "full",
        "high",
        "low",
    }
)


def _normalize_phrase(text: str) -> str:
    return re.sub(r"[\s\-_]+", " ", text.lower()).strip()


def _word_tokens(text: str) -> list[str]:
    return _WORD_TOKEN_RE.findall(text.lower())


def _stem_forms(word: str) -> frozenset[str]:
    """Return word plus conservative light-stemmed English variants for words >= 4 chars."""
    w = word.lower()
    forms = {w}
    if len(w) < 4 or not w.isalpha():
        return frozenset(forms)
    if w.endswith("ies") and len(w) >= 5:
        forms.add(w[:-3] + "y")
    if w.endswith("ing") and len(w) >= 5:
        base = w[:-3]
        if len(base) >= 3:
            forms.add(base)
            if base[-1] == base[-2]:
                forms.add(base[:-1])
            if not base.endswith("e"):
                forms.add(base + "e")
    if w.endswith("ed") and len(w) >= 5:
        base = w[:-2]
        if len(base) >= 3:
            forms.add(base)
            forms.add(w[:-1])
            if base[-1] == base[-2]:
                forms.add(base[:-1])
            if base.endswith("i") and len(base) >= 4:
                forms.add(base[:-1] + "y")
    if w.endswith("es") and len(w) >= 4:
        if w.endswith(("shes", "ches", "xes", "zes", "sses", "ses")):
            forms.add(w[:-2])
        forms.add(w[:-1])
    elif w.endswith("s") and len(w) >= 4 and not w.endswith(("ss", "us", "is")):
        forms.add(w[:-1])
    return frozenset(forms)


def _tokens_match(a: str, b: str) -> bool:
    if a == b:
        return True
    if len(a) < 4 or len(b) < 4:
        return False
    return bool(_stem_forms(a) & _stem_forms(b))


def _find_stemmed_phrase_spans(
    phrase_tokens: list[str],
    haystack_tokens: list[str],
) -> tuple[list[tuple[int, int]], bool]:
    """Return (matched_spans, has_exact_word_match) for contiguous word-boundary phrase tokens."""
    n = len(phrase_tokens)
    if n == 0 or len(haystack_tokens) < n:
        return [], False
    spans: list[tuple[int, int]] = []
    has_exact = False
    for idx in range(len(haystack_tokens) - n + 1):
        window = haystack_tokens[idx : idx + n]
        if window == phrase_tokens:
            spans.append((idx, idx + n))
            has_exact = True
        elif all(_tokens_match(p, h) for p, h in zip(phrase_tokens, window)):
            spans.append((idx, idx + n))
    return spans, has_exact


def _has_stemmed_phrase(phrase_tokens: list[str], haystack_tokens: list[str]) -> tuple[bool, bool]:
    spans, exact = _find_stemmed_phrase_spans(phrase_tokens, haystack_tokens)
    return bool(spans), exact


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


def _match_term_tokens(term_tokens: list[str], haystack_tokens: list[str]) -> tuple[bool, bool]:
    """Return (matched, is_exact) using strict word-boundary token matching + light English stemming."""
    if not term_tokens or not haystack_tokens:
        return False, False
    return _has_stemmed_phrase(term_tokens, haystack_tokens)


def _search_design_benchmarks(query: str, limit: int) -> list[dict[str, Any]]:
    cards = load_design_cards()
    raw_low = query.strip().lower()
    raw_tokens = _word_tokens(raw_low)
    terms = _design_query_terms(raw_low)
    if not terms or not raw_tokens:
        return []

    scored: list[tuple[int, int, int, str, dict[str, Any]]] = []
    for card in cards:
        cid_low = card["id"].lower()
        title_tokens = _word_tokens(card["title"])
        kw_low = card["keywords"].lower()
        kw_tokens_full = _word_tokens(kw_low)
        kw_items = [k.strip() for k in re.split(r"[,;/]", kw_low) if k.strip()]
        kw_items_tokens = [_word_tokens(k) for k in kw_items]
        kw_items_tokens = [toks for toks in kw_items_tokens if toks]
        bm_tokens = _word_tokens(card["benchmarks"])
        core_tokens = _word_tokens(f"{card['core_pattern']} {card['when_to_use']}")
        pit_tokens = _word_tokens(card["pitfalls"])

        score = 0
        matched_terms = 0
        phrase_covered_word_indices: set[int] = set()

        if raw_low == cid_low:
            score += 120
        elif len(raw_tokens) >= 2:
            hit_t, exact_t = _has_stemmed_phrase(raw_tokens, title_tokens)
            if hit_t:
                score += 40 if exact_t else 34
                phrase_covered_word_indices.update(range(len(raw_tokens)))

            exact_kw_item = any(toks == raw_tokens for toks in kw_items_tokens)
            stemmed_kw_item = any(
                len(toks) == len(raw_tokens) and all(_tokens_match(a, b) for a, b in zip(toks, raw_tokens))
                for toks in kw_items_tokens
            )
            if exact_kw_item:
                score += 48
                phrase_covered_word_indices.update(range(len(raw_tokens)))
            elif stemmed_kw_item:
                score += 42
                phrase_covered_word_indices.update(range(len(raw_tokens)))
            else:
                hit_k, exact_k = _has_stemmed_phrase(raw_tokens, kw_tokens_full)
                if hit_k:
                    score += 34 if exact_k else 28
                    phrase_covered_word_indices.update(range(len(raw_tokens)))

            hit_b, exact_b = _has_stemmed_phrase(raw_tokens, bm_tokens)
            if hit_b:
                score += 34 if exact_b else 28
                phrase_covered_word_indices.update(range(len(raw_tokens)))
            else:
                hit_c, _ = _has_stemmed_phrase(raw_tokens, core_tokens)
                if hit_c:
                    score += 12
                    phrase_covered_word_indices.update(range(len(raw_tokens)))

        # Multi-word English compound-phrase boost (e.g., "dual wielding", "bullet time",
        # "slow motion", "hub fast travel", "enemy health bar", "floating damage numbers")
        if len(raw_tokens) >= 2:
            matched_phrase_entries: list[tuple[tuple[str, ...], list[tuple[int, int]], bool]] = []
            seen_phrase_keys: set[tuple[str, ...]] = set()
            for kw_toks in kw_items_tokens:
                if len(kw_toks) < 2:
                    continue
                key = tuple(kw_toks)
                if key in seen_phrase_keys:
                    continue
                spans, exact_p = _find_stemmed_phrase_spans(kw_toks, raw_tokens)
                if spans:
                    seen_phrase_keys.add(key)
                    matched_phrase_entries.append((key, spans, exact_p))

            # Keep only maximal matched phrases so sub-phrases don't double-score
            all_spans = [sp for _, sps, _ in matched_phrase_entries for sp in sps]
            for key, spans, exact_p in matched_phrase_entries:
                is_subsumed = all(
                    any((o_start <= s_start and o_end >= s_end and (o_start, o_end) != (s_start, s_end)) for o_start, o_end in all_spans)
                    for s_start, s_end in spans
                )
                for s_start, s_end in spans:
                    phrase_covered_word_indices.update(range(s_start, s_end))
                if is_subsumed:
                    continue
                # Avoid double-adding if the full query already received the full-query exact/stemmed keyword bonus
                covers_full_query = any(s == 0 and e == len(raw_tokens) for s, e in spans)
                if not covers_full_query:
                    score += 36 if exact_p else 30

        # Build word-index span for each query term so we know whether a generic modifier
        # word was matched inside a multi-word phrase or standalone.
        term_word_cursor = 0
        for term in terms:
            t_tokens = _word_tokens(term)
            if not t_tokens:
                continue
            t_start = term_word_cursor
            t_end = term_word_cursor + len(t_tokens)
            term_word_cursor = t_end

            term_score = 0
            term_hit = False

            if term == cid_low:
                term_score += 60
                term_hit = True

            hit, exact = _match_term_tokens(t_tokens, title_tokens)
            if hit:
                term_score += 28 if exact else 24
                term_hit = True

            exact_kw_single = any(toks == t_tokens for toks in kw_items_tokens)
            stemmed_kw_single = any(
                len(toks) == len(t_tokens) and all(_tokens_match(a, b) for a, b in zip(toks, t_tokens))
                for toks in kw_items_tokens
            )
            if exact_kw_single:
                term_score += 24
                term_hit = True
            elif stemmed_kw_single:
                term_score += 21
                term_hit = True
            else:
                hit, exact = _match_term_tokens(t_tokens, kw_tokens_full)
                if hit:
                    term_score += 20 if exact else 17
                    term_hit = True

            hit, exact = _match_term_tokens(t_tokens, bm_tokens)
            if hit:
                term_score += 20 if exact else 17
                term_hit = True

            hit, exact = _match_term_tokens(t_tokens, core_tokens)
            if hit:
                term_score += 6 if exact else 5
                term_hit = True
            else:
                hit_p, exact_p = _match_term_tokens(t_tokens, pit_tokens)
                if hit_p:
                    term_score += 3 if exact_p else 2
                    term_hit = True

            if term_hit:
                is_standalone_generic = (
                    len(t_tokens) == 1
                    and t_tokens[0] in _GENERIC_MODIFIER_WORDS
                    and not any(idx in phrase_covered_word_indices for idx in range(t_start, t_end))
                )
                if is_standalone_generic and len(raw_tokens) >= 2:
                    term_score = max(1, term_score // 6)
                score += term_score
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
        fp_range = f"{fp_items[0]['id']}..{fp_items[-1]['id']}" if fp_items else "FP-01..FP-10"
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
