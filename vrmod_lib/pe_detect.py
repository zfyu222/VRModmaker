"""Static PE, engine, graphics API, VR runtime, and anti-cheat detection."""

from __future__ import annotations

import hashlib
import os
import re
import struct
from pathlib import Path
from typing import Any

PE_MACHINE_MAP = {
    0x014C: "x86",
    0x8664: "x64",
}

_DLL_TOKEN_RE = re.compile(rb"[A-Za-z0-9_.\-]{2,64}\.dll", re.IGNORECASE)

_GRAPHICS_API_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("D3D12", ("d3d12.dll", "d3d12core.dll")),
    ("D3D11", ("d3d11.dll",)),
    ("D3D10", ("d3d10.dll", "d3d10_1.dll")),
    ("D3D9", ("d3d9.dll",)),
    ("Vulkan", ("vulkan-1.dll",)),
    ("OpenGL", ("opengl32.dll",)),
)

_VR_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("OpenXR", ("openxr_loader.dll",)),
    ("OpenVR", ("openvr_api.dll",)),
)

_ANTICHEAT_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("EasyAntiCheat", ("easyanticheat", "start_protected_game.exe", "eac_launcher")),
    ("BattlEye", ("battleye", "beclient", "beservice", "_be.exe")),
    ("Vanguard", ("vgk.sys", "vgc.exe", "riotvanguard")),
    ("nProtect/GameGuard", ("gameguard", "gamemon.des", "npggnt")),
    ("Denuvo", ("denuvo",)),
    ("Ricochet", ("ricochet", "randgrid.sys")),
    ("XIGNCODE", ("xigncode", "xcorona")),
)

_IGNORED_EXE_TOKENS = (
    "unins",
    "vc_redist",
    "vcredist",
    "dxsetup",
    "dxwebsetup",
    "crashreport",
    "crashhandler",
    "unitycrashhandler",
    "ueprereqsetup",
    "ue4prereqsetup",
    "redist",
    "setup",
)


def read_pe_machine(exe_path: Path) -> tuple[int, str]:
    """Read COFF machine field from a PE file and return (machine_id, arch_name)."""
    with exe_path.open("rb") as fh:
        dos_header = fh.read(0x40)
        if len(dos_header) < 0x40 or dos_header[:2] != b"MZ":
            raise ValueError(f"Not a valid PE/MZ executable: {exe_path}")
        pe_offset = struct.unpack_from("<I", dos_header, 0x3C)[0]
        fh.seek(pe_offset)
        pe_sig = fh.read(4)
        if pe_sig != b"PE\x00\x00":
            raise ValueError(f"Missing PE signature in {exe_path}")
        machine_bytes = fh.read(2)
        if len(machine_bytes) != 2:
            raise ValueError(f"Truncated COFF header in {exe_path}")
        machine = struct.unpack("<H", machine_bytes)[0]
    arch = PE_MACHINE_MAP.get(machine)
    if arch is None:
        raise ValueError(f"Unsupported PE machine type 0x{machine:04X} in {exe_path}")
    return machine, arch


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_ascii_dll_hints(exe_path: Path, max_bytes: int = 8_000_000) -> set[str]:
    """Fast bounded ASCII scan for embedded DLL names in an executable."""
    with exe_path.open("rb") as fh:
        data = fh.read(max_bytes)
    hints = {m.group(0).decode("ascii", errors="ignore").lower() for m in _DLL_TOKEN_RE.finditer(data)}
    # Also scan lowercased raw bytes for common anti-cheat strings lacking .dll suffix
    lower = data.lower()
    for _label, tokens in _ANTICHEAT_MARKERS:
        for tok in tokens:
            if tok.encode("ascii") in lower:
                hints.add(tok)
    return hints


def _walk_bounded(root: Path, max_depth: int = 4, max_entries: int = 10_000) -> tuple[list[str], list[Path]]:
    rel_paths: list[str] = []
    files: list[Path] = []
    root_depth = len(root.resolve().parts)
    for current, dirnames, filenames in os.walk(root):
        cur_path = Path(current)
        depth = len(cur_path.resolve().parts) - root_depth
        if depth >= max_depth:
            dirnames[:] = []
        rel_dir = "" if cur_path == root else cur_path.relative_to(root).as_posix().lower()
        if rel_dir:
            rel_paths.append(rel_dir)
        for name in filenames:
            if len(files) >= max_entries:
                return rel_paths, files
            fpath = cur_path / name
            files.append(fpath)
            rel_paths.append(fpath.relative_to(root).as_posix().lower())
    return rel_paths, files


def _pick_primary_exe(game_dir: Path, files: list[Path], exe_override: Path | None) -> Path | None:
    if exe_override is not None:
        return exe_override.resolve()
    candidates = [f for f in files if f.suffix.lower() == ".exe"]
    if not candidates:
        return None

    def score(path: Path) -> tuple[int, int, int]:
        name = path.name.lower()
        rel_parts = len(path.relative_to(game_dir).parts)
        is_shipping = 1 if ("-win64-shipping.exe" in name or "-win32-shipping.exe" in name) else 0
        is_ignored = 1 if any(tok in name for tok in _IGNORED_EXE_TOKENS) else 0
        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        # Prefer shipping exe, non-utility exe, larger binary, closer to root.
        return (is_shipping, -is_ignored, size - rel_parts * 1024)

    candidates.sort(key=score, reverse=True)
    return candidates[0].resolve()


def _detect_engine_and_route(
    rel_paths: list[str],
    basenames: set[str],
    dll_hints: set[str],
) -> tuple[str, str, str]:
    exts = {os.path.splitext(b)[1] for b in basenames}
    has_ue_bins = any("engine/binaries" in p for p in rel_paths)
    has_ue_shipping = any(b.endswith(("-win64-shipping.exe", "-win32-shipping.exe")) for b in basenames)
    has_ue_iostore = ".pak" in exts and (".ucas" in exts or ".utoc" in exts)
    if has_ue_bins or has_ue_shipping or has_ue_iostore:
        return (
            "Unreal Engine",
            "uevr-companion",
            "vendor/vr-modding-playbook/docs/uevr-route.md",
        )

    has_unity = "unityplayer.dll" in basenames or "unityplayer.dll" in dll_hints
    has_managed_dir = any("_data/managed" in p for p in rel_paths)
    if has_unity or has_managed_dir:
        if "gameassembly.dll" in basenames or "gameassembly.dll" in dll_hints:
            return (
                "Unity-IL2CPP",
                "unity-uuvr-hybrid",
                "UUVR / BepInEx (IL2CPP) + vendor/vr-modding-playbook/docs/start-new-port.md",
            )
        if has_managed_dir or "assembly-csharp.dll" in basenames:
            return (
                "Unity-Mono",
                "unity-uuvr-hybrid",
                "UUVR / BepInEx (Mono) + vendor/vr-modding-playbook/docs/start-new-port.md",
            )
        return (
            "Unity",
            "unity-uuvr-hybrid",
            "UUVR / BepInEx + vendor/vr-modding-playbook/docs/start-new-port.md",
        )

    if "re_chunk_000.pak" in basenames:
        return (
            "RE Engine",
            "reframework",
            "praydog/REFramework + vendor/vr-modding-playbook/docs/start-new-port.md",
        )

    if ".pck" in exts and (
        any("godot" in b for b in basenames) or any("godot" in h for h in dll_hints)
    ):
        return (
            "Godot",
            "vrframework-re-owned",
            "vendor/vrframework + vendor/vr-modding-playbook/docs/start-new-port.md",
        )

    if "engine2.dll" in basenames or "engine2.dll" in dll_hints:
        return (
            "Source 2",
            "vrframework-re-owned",
            "vendor/vrframework + vendor/vr-modding-playbook/docs/start-new-port.md",
        )
    if "tier0.dll" in basenames or "tier0.dll" in dll_hints:
        return (
            "Source",
            "vrframework-re-owned",
            "vendor/vrframework + vendor/vr-modding-playbook/docs/start-new-port.md",
        )

    if ".esm" in exts or ".ba2" in exts:
        return (
            "Creation Engine",
            "vrframework-re-owned",
            "vendor/vrframework + vendor/vr-modding-playbook/docs/start-new-port.md",
        )

    return (
        "Custom / Unknown",
        "vrframework-re-owned",
        "vendor/vrframework + vendor/vr-modding-playbook/docs/start-new-port.md",
    )


def detect_game(target_path: Path, exe_override: Path | None = None) -> dict[str, Any]:
    """Run static PE and directory-based detection on a game directory or executable."""
    resolved = target_path.resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Target path not found: {resolved}")

    if resolved.is_file():
        game_dir = resolved.parent
        primary_exe = resolved
        rel_paths, files = _walk_bounded(game_dir, max_depth=4)
    else:
        game_dir = resolved
        rel_paths, files = _walk_bounded(game_dir, max_depth=4)
        primary_exe = _pick_primary_exe(game_dir, files, exe_override)

    basenames = {f.name.lower() for f in files}
    arch = "unknown"
    pe_machine: int | None = None
    exe_sha256 = "unknown"
    dll_hints: set[str] = set()
    pe_error: str | None = None

    if primary_exe is not None and primary_exe.is_file():
        try:
            pe_machine, arch = read_pe_machine(primary_exe)
        except ValueError as exc:
            pe_error = str(exc)
        try:
            exe_sha256 = sha256_file(primary_exe)
        except OSError as exc:
            pe_error = pe_error or str(exc)
        try:
            dll_hints = scan_ascii_dll_hints(primary_exe)
        except OSError:
            pass

    all_tokens = basenames | dll_hints
    engine, route, route_ref = _detect_engine_and_route(rel_paths, basenames, dll_hints)

    graphics_apis = [
        label
        for label, markers in _GRAPHICS_API_MARKERS
        if any(m in all_tokens for m in markers)
    ]
    existing_vr = [
        label
        for label, markers in _VR_MARKERS
        if any(m in all_tokens for m in markers)
    ]

    rel_joined = "\n".join(rel_paths)
    anticheat: list[str] = []
    for label, markers in _ANTICHEAT_MARKERS:
        if any(m in all_tokens or m in rel_joined for m in markers):
            anticheat.append(label)

    warnings: list[str] = []
    if pe_error:
        warnings.append(f"PE inspection issue: {pe_error}")
    if anticheat:
        warnings.append(
            f"Anti-cheat/DRM hint detected ({', '.join(anticheat)}). "
            "Informational only: check publisher modding policy and offline modes; "
            "never attempt to bypass anti-cheat or DRM."
        )

    return {
        "game_dir": str(game_dir),
        "primary_exe": str(primary_exe) if primary_exe else None,
        "arch": arch,
        "pe_machine": f"0x{pe_machine:04X}" if pe_machine is not None else None,
        "exe_sha256": exe_sha256,
        "engine": engine,
        "engine_evidence": "[STATIC]",
        "graphics_apis": graphics_apis,
        "graphics_api_evidence": "[STATIC] (verify live at runtime)",
        "existing_vr": existing_vr,
        "anticheat": anticheat,
        "recommended_route": route,
        "route_reference": route_ref,
        "route_evidence": "[INFERENCE]",
        "warnings": warnings,
        "files_scanned": len(files),
    }


def format_detect_markdown(result: dict[str, Any]) -> str:
    """Format detection results as compact Markdown lines."""
    apis = ", ".join(result["graphics_apis"]) if result["graphics_apis"] else "unknown"
    vrs = ", ".join(result["existing_vr"]) if result["existing_vr"] else "none detected"
    ac = ", ".join(result["anticheat"]) if result["anticheat"] else "none detected"
    lines = [
        f"- Primary executable: `{result['primary_exe'] or 'none found'}` `[STATIC]`",
        f"- Architecture: `{result['arch']}` ({result['pe_machine'] or 'n/a'}) `[STATIC]`",
        f"- SHA-256: `{result['exe_sha256']}` `[STATIC]`",
        f"- Engine: `{result['engine']}` {result['engine_evidence']}",
        f"- Graphics API hints: `{apis}` {result['graphics_api_evidence']}",
        f"- Existing VR libraries: `{vrs}` `[STATIC]`",
        f"- Anti-cheat / DRM hints: `{ac}` `[STATIC]`",
        f"- Recommended route: `{result['recommended_route']}` -> `{result['route_reference']}` {result['route_evidence']}",
        f"- Files scanned (depth <= 4): {result['files_scanned']}",
    ]
    for w in result["warnings"]:
        lines.append(f"- **Warning:** {w}")
    return "\n".join(lines)
