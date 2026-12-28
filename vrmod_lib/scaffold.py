"""Per-game workspace scaffolding and status summary parsing."""

from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path
from typing import Any

from .paths import DEFAULT_GAMES_DIR, TEMPLATES_DIR
from .pe_detect import detect_game, format_detect_markdown

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

_TEMPLATE_FILES = (
    "AGENTS.md",
    "CLAUDE.md",
    "STATUS.md",
    "TARGET_PROFILE.md",
    "RESEARCH.md",
    "GAMEPLAY_ANALYSIS.md",
    "VR_DESIGN.md",
    "CONTROLS.md",
    "DECISIONS.md",
    "BUGS.md",
)


def validate_slug(slug: str) -> str:
    if not _SLUG_RE.match(slug):
        raise ValueError(
            f"Invalid slug {slug!r}. Use lowercase letters, digits, '-' or '_' (max 64 chars)."
        )
    return slug


def _render_template(text: str, mapping: dict[str, str]) -> str:
    out = text
    for key, val in mapping.items():
        out = out.replace("{{" + key + "}}", val)
    return out


def init_game(
    slug: str,
    name: str,
    game_dir: Path | None = None,
    exe: Path | None = None,
    games_root: Path = DEFAULT_GAMES_DIR,
    force: bool = False,
) -> Path:
    """Create games/<slug>/ with 10 rendered living docs, mod/, and runs/."""
    validate_slug(slug)
    if not name.strip():
        raise ValueError("Game name must not be empty.")

    target_dir = games_root.resolve() / slug
    if target_dir.exists() and not force:
        # Fail closed if any living doc already exists without --force
        existing = [f for f in _TEMPLATE_FILES if (target_dir / f).exists()]
        if existing:
            raise FileExistsError(
                f"Game workspace already contains {', '.join(existing)}: {target_dir}. "
                "Pass --force to overwrite templates."
            )

    detect_result: dict[str, Any] | None = None
    if game_dir is not None:
        detect_result = detect_game(game_dir, exe_override=exe)
    elif exe is not None:
        detect_result = detect_game(exe)

    today = _dt.date.today().isoformat()
    if detect_result:
        apis = ", ".join(detect_result["graphics_apis"]) or "unknown"
        ac = ", ".join(detect_result["anticheat"]) or "none detected"
        mapping = {
            "GAME_NAME": name.strip(),
            "GAME_SLUG": slug,
            "DATE": today,
            "GAME_DIR": detect_result["game_dir"],
            "EXE_PATH": detect_result["primary_exe"] or "TBD",
            "EXE_SHA256": detect_result["exe_sha256"],
            "ENGINE": detect_result["engine"],
            "ARCH": detect_result["arch"],
            "GRAPHICS_API": apis,
            "RECOMMENDED_ROUTE": detect_result["recommended_route"],
            "ANTICHEAT": ac,
            "DETECT_SECTION": format_detect_markdown(detect_result),
        }
    else:
        mapping = {
            "GAME_NAME": name.strip(),
            "GAME_SLUG": slug,
            "DATE": today,
            "GAME_DIR": "TBD",
            "EXE_PATH": "TBD",
            "EXE_SHA256": "TBD",
            "ENGINE": "TBD",
            "ARCH": "TBD",
            "GRAPHICS_API": "TBD",
            "RECOMMENDED_ROUTE": "TBD (run vrmod.py detect)",
            "ANTICHEAT": "unknown (not scanned)",
            "DETECT_SECTION": "- Not scanned yet. Run `vrmod.py detect <game-dir>`.",
        }

    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "mod").mkdir(exist_ok=True)
    (target_dir / "runs").mkdir(exist_ok=True)

    for filename in _TEMPLATE_FILES:
        src = TEMPLATES_DIR / filename
        if not src.is_file():
            raise FileNotFoundError(f"Missing template: {src}")
        rendered = _render_template(src.read_text(encoding="utf-8"), mapping)
        (target_dir / filename).write_text(rendered, encoding="utf-8")

    return target_dir


def _extract_field(text: str, prefix: str) -> str:
    pattern = re.compile(rf"^\s*-\s*{re.escape(prefix)}\s*(.+?)\s*$", re.MULTILINE)
    match = pattern.search(text)
    return match.group(1).strip("` ") if match else "unknown"


def _parse_status_file(slug: str, status_path: Path) -> dict[str, str]:
    text = status_path.read_text(encoding="utf-8")
    updated_match = re.search(r"^Updated:\s*(.+?)\s*$", text, re.MULTILINE)
    return {
        "slug": slug,
        "updated": updated_match.group(1) if updated_match else "unknown",
        "stage": _extract_field(text, "Stage:"),
        "runtime": _extract_field(text, "Runtime target:"),
        "stereo": _extract_field(text, "Stereo strategy:"),
        "engine_info": _extract_field(text, "Engine / Arch / API:"),
        "route": _extract_field(text, "Recommended route:"),
        "open_bugs": _extract_field(text, "Open bugs:"),
        "next_action": _extract_field(text, "Next action:"),
    }


def list_game_statuses(
    games_root: Path = DEFAULT_GAMES_DIR,
    slug: str | None = None,
) -> list[dict[str, str]]:
    root = games_root.resolve()
    if not root.exists():
        return []
    if slug is not None:
        validate_slug(slug)
        status_path = root / slug / "STATUS.md"
        if not status_path.is_file():
            raise FileNotFoundError(f"No STATUS.md found for game {slug!r} under {root}")
        return [_parse_status_file(slug, status_path)]

    items: list[dict[str, str]] = []
    for child in sorted(root.iterdir()):
        status_path = child / "STATUS.md"
        if child.is_dir() and status_path.is_file():
            items.append(_parse_status_file(child.name, status_path))
    return items
