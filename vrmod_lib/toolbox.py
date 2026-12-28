"""External reverse-engineering toolbox integration (e.g. D:\\StaticHanHua\\Tools)."""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from .paths import REPO_ROOT

TOOLS_CONFIG = REPO_ROOT / "tools.json"
TOOLS_LOCAL_CONFIG = REPO_ROOT / "tools.local.json"
_FILE_ATTRIBUTE_REPARSE_POINT = 0x0400
_INVALID_FILE_ATTRIBUTES = 0xFFFFFFFF


def load_toolbox_config() -> dict[str, Any]:
    """Load tools.json merged with optional gitignored tools.local.json and env override."""
    if not TOOLS_CONFIG.is_file():
        raise FileNotFoundError(f"Missing toolbox config: {TOOLS_CONFIG}")
    cfg = json.loads(TOOLS_CONFIG.read_text(encoding="utf-8"))
    if TOOLS_LOCAL_CONFIG.is_file():
        local_cfg = json.loads(TOOLS_LOCAL_CONFIG.read_text(encoding="utf-8"))
        if isinstance(local_cfg.get("external_tools_root"), str):
            cfg["external_tools_root"] = local_cfg["external_tools_root"]
        if isinstance(local_cfg.get("tools"), dict):
            merged = dict(cfg.get("tools", {}))
            for name, entry in local_cfg["tools"].items():
                if isinstance(entry, dict) and isinstance(merged.get(name), dict):
                    merged[name] = {**merged[name], **entry}
                else:
                    merged[name] = entry
            cfg["tools"] = merged
    env_root = os.environ.get("VRMOD_RE_TOOLS_ROOT")
    if env_root:
        cfg["external_tools_root"] = env_root
    return cfg


def _resolve_tool_path(root: Path, raw: str) -> Path:
    p = Path(raw)
    return p if p.is_absolute() else (root / p)


def _rea_paths(root: Path, spec: dict[str, Any]) -> dict[str, Path]:
    ghidra_dir = _resolve_tool_path(root, spec["ghidra_dir"])
    java_home = _resolve_tool_path(root, spec["java_home"])
    return {
        "node": _resolve_tool_path(root, spec["node"]),
        "entry": _resolve_tool_path(root, spec["entry"]),
        "ghidra_dir": ghidra_dir,
        "ghidra_headless": ghidra_dir / "support" / "analyzeHeadless.bat",
        "java_home": java_home,
        "java_exe": java_home / "bin" / "java.exe",
        "cli_script": _resolve_tool_path(root, spec["cli_script"]) if spec.get("cli_script") else Path(),
    }


def inspect_toolbox() -> dict[str, Any]:
    """Check availability of every configured external reverse-engineering tool."""
    cfg = load_toolbox_config()
    root = Path(cfg["external_tools_root"])
    items: list[dict[str, Any]] = []

    for name, spec in cfg.get("tools", {}).items():
        category = spec.get("category", "misc")
        engines = spec.get("engines", [])
        desc = spec.get("description", "")
        if name == "rea":
            paths = _rea_paths(root, spec)
            required = ("node", "entry", "ghidra_headless", "java_exe")
            missing = [f"{k}={paths[k]}" for k in required if not paths[k].is_file()]
            items.append(
                {
                    "name": name,
                    "category": category,
                    "engines": engines,
                    "description": desc,
                    "available": len(missing) == 0,
                    "path": str(paths["entry"]),
                    "components": {k: str(v) for k, v in paths.items()},
                    "missing": missing,
                }
            )
        else:
            p = _resolve_tool_path(root, spec["path"])
            exists = p.exists()
            items.append(
                {
                    "name": name,
                    "category": category,
                    "engines": engines,
                    "description": desc,
                    "available": exists,
                    "path": str(p),
                    "missing": [] if exists else [str(p)],
                }
            )

    ready = sum(1 for item in items if item["available"])
    return {
        "external_tools_root": str(root),
        "ready_count": ready,
        "total_count": len(items),
        "tools": items,
    }


def format_toolbox_text(info: dict[str, Any]) -> str:
    """Format toolbox inspection output as a compact aligned CLI table."""
    lines = [
        f"RE Toolbox root: {info['external_tools_root']} ({info['ready_count']}/{info['total_count']} ready)",
    ]
    tools = info["tools"]
    if not tools:
        return "\n".join(lines)
    name_w = max(len(t["name"]) for t in tools)
    cat_w = max(len(t["category"]) for t in tools)
    for t in tools:
        tag = "[READY  ]" if t["available"] else "[MISSING]"
        eng = ",".join(t["engines"])
        lines.append(f"  {tag} {t['name']:<{name_w}}  {t['category']:<{cat_w}}  [{eng}]  {t['path']}")
        if t["missing"] and t["name"] == "rea":
            for m in t["missing"]:
                lines.append(f"            missing: {m}")
    return "\n".join(lines)


def _is_reparse_point_win(path: Path) -> bool:
    if os.name != "nt":
        return False
    try:
        attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
    except Exception:
        return False
    if attrs == _INVALID_FILE_ATTRIBUTES:
        return False
    return bool(attrs & _FILE_ATTRIBUTE_REPARSE_POINT)


def is_reparse_or_unc(raw_path: str | Path) -> tuple[bool, str | None]:
    """Detect UNC paths, symlinks, or Windows NTFS junctions/reparse points."""
    text = str(raw_path)
    if text.startswith("\\\\") or text.startswith("//"):
        return True, f"UNC path is not supported by Windows REA Ghidra: {text}"
    p = Path(text)
    if not p.is_absolute():
        p = Path(os.path.abspath(text))
    # Walk lexical path and every parent without calling resolve(), so junctions stay visible.
    for candidate in (p, *p.parents):
        if str(candidate) in ("", candidate.anchor):
            continue
        if candidate.is_symlink():
            return True, f"symlink component is not supported by Windows REA Ghidra: {candidate}"
        if _is_reparse_point_win(candidate):
            return True, f"reparse point / junction is not supported by Windows REA Ghidra: {candidate}"
    return False, None


def _build_rea_env(paths: dict[str, Path]) -> dict[str, str]:
    env = os.environ.copy()
    env["REA_ANALYSIS_PROVIDER"] = "ghidra"
    env["GHIDRA_INSTALL_DIR"] = str(paths["ghidra_dir"])
    env["JAVA_HOME"] = str(paths["java_home"])
    env["PATH"] = f"{paths['java_home'] / 'bin'}{os.pathsep}{env.get('PATH', '')}"
    return env


def _load_ready_rea() -> tuple[dict[str, Path] | None, str | None]:
    cfg = load_toolbox_config()
    root = Path(cfg["external_tools_root"])
    spec = cfg.get("tools", {}).get("rea")
    if not isinstance(spec, dict):
        return None, "tools.json missing 'rea' configuration"
    paths = _rea_paths(root, spec)
    for key in ("node", "entry", "ghidra_headless", "java_exe"):
        if not paths[key].is_file():
            return None, f"missing REA dependency ({key}): {paths[key]}"
    return paths, None


def run_rea(rea_args: list[str], timeout_sec: int = 1800) -> int:
    """Invoke REA CLI with the configured Ghidra backend and Windows NTFS path guard."""
    paths, err = _load_ready_rea()
    if err or paths is None:
        sys.stderr.write(f"ERROR: {err}\n")
        return 2

    if not rea_args:
        sys.stderr.write("ERROR: Provide REA subcommand arguments (e.g. doctor --provider ghidra --json).\n")
        return 2

    # Guard file-like positional arguments against UNC paths, symlinks, and NTFS junctions.
    for arg in rea_args:
        if arg.startswith("-"):
            continue
        is_unc = arg.startswith("\\\\") or arg.startswith("//")
        looks_like_path = is_unc or Path(arg).exists() or ("\\" in arg) or ("/" in arg)
        if looks_like_path:
            blocked, reason = is_reparse_or_unc(arg)
            if blocked:
                sys.stderr.write(
                    f"ERROR: {reason}\n"
                    "Copy the target EXE/DLL to a real local NTFS folder (e.g. games/<slug>/runs/analysis/) "
                    "and record its SHA-256 before running REA.\n"
                )
                return 2

    cmd = [str(paths["node"]), str(paths["entry"]), *rea_args]
    env = _build_rea_env(paths)
    try:
        proc = subprocess.run(cmd, env=env, timeout=timeout_sec)
        return proc.returncode
    except subprocess.TimeoutExpired:
        sys.stderr.write(f"ERROR: REA command timed out after {timeout_sec}s.\n")
        return 2


def check_rea_doctor(timeout_sec: int = 60) -> tuple[bool, str]:
    """Run `rea doctor --provider ghidra --json` and return (healthy, compact_summary)."""
    paths, err = _load_ready_rea()
    if err or paths is None:
        return False, err or "REA not configured"
    cmd = [str(paths["node"]), str(paths["entry"]), "doctor", "--provider", "ghidra", "--json"]
    try:
        proc = subprocess.run(
            cmd,
            env=_build_rea_env(paths),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
    except subprocess.TimeoutExpired:
        return False, f"REA doctor timed out after {timeout_sec}s"
    if not proc.stdout.strip():
        return False, f"REA doctor returned no JSON (exit {proc.returncode}): {proc.stderr.strip()}"
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return False, f"Could not parse REA doctor JSON: {exc}"
    healthy = bool(data.get("healthy") is True)
    scope = {c.get("name"): c.get("detail", "") for c in data.get("scope_checks", []) if isinstance(c, dict)}
    node_ver = scope.get("node", "?")
    ghidra_ver = scope.get("ghidra-version", "?")
    java_ver = scope.get("ghidra-java", "?").split(";")[0]
    summary = f"healthy={healthy} (node={node_ver}, ghidra={ghidra_ver}, java={java_ver})"
    if not healthy:
        bad = [c.get("name") for c in data.get("scope_checks", []) if isinstance(c, dict) and not c.get("ok")]
        if bad:
            summary += f" failing={','.join(bad)}"
    return healthy, summary
