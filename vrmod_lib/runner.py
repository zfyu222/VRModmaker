"""CLI orchestrator helpers: doctor, stereo harness, xr-tape, and xr-sim runner."""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Iterable

from .paths import (
    CLAUDE_SKILLS_DIR,
    EXPECTED_SKILLS,
    EXPECTED_VENDOR_REPOS,
    REPO_ROOT,
    SKILLS_DIR,
    VENDOR_DIR,
    VENV_PYTHON,
    harness_script,
    python_exe,
    vendor_manifest,
    vrref_tests_exe,
    xrsim_dll,
    xrsim_runtime_json,
    xrtape_check_script,
    xrtape_dll,
    xrtape_layer_dir,
    xrtape_manifest,
)
from .pe_detect import read_pe_machine
from .toolbox import inspect_toolbox

HARNESS_TOOLS = (
    "frame_check",
    "eye_freshness",
    "upright_check",
    "eye_flicker",
    "tile_change",
    "ab_judge",
    "check_expect",
    "trace_query",
)

_BANNED_VOICE_NAMES = (
    "vr-playtest-loop",
    "voice_capture.py",
    "interleave.py",
)


def is_process_elevated() -> bool:
    """Return True if the current Windows process holds administrator privileges."""
    if os.name != "nt":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _has_utf8_bom(path: Path) -> bool:
    with path.open("rb") as fh:
        return fh.read(3) == b"\xef\xbb\xbf"


def _check_json_bom_free(path: Path) -> tuple[bool, str]:
    if not path.is_file():
        return False, f"missing: {path}"
    if _has_utf8_bom(path):
        return False, f"contains UTF-8 BOM: {path}"
    try:
        json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"invalid JSON ({exc}): {path}"
    return True, f"ok ({path.name})"


def _find_vs_vcvars(name: str) -> Path | None:
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    vswhere = Path(pf86) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    if not vswhere.is_file():
        return None
    try:
        proc = subprocess.run(
            [
                str(vswhere),
                "-latest",
                "-requires",
                "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                "-property",
                "installationPath",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except OSError:
        return None
    install_path = proc.stdout.strip().splitlines()[0] if proc.stdout.strip() else ""
    if not install_path:
        return None
    bat = Path(install_path) / "VC" / "Auxiliary" / "Build" / name
    return bat if bat.is_file() else None


def _dir_tree_snapshot(root: Path) -> dict[str, bytes]:
    snap: dict[str, bytes] = {}
    for item in sorted(root.rglob("*")):
        if not item.is_file():
            continue
        if "__pycache__" in item.parts or item.suffix.lower() in {".pyc", ".pyo"}:
            continue
        rel = item.relative_to(root).as_posix()
        snap[rel] = item.read_bytes()
    return snap


def _check_toml_rea(path: Path) -> tuple[bool, str]:
    if not path.is_file():
        return False, f"missing: {path}"
    if _has_utf8_bom(path):
        return False, f"contains UTF-8 BOM: {path}"
    try:
        parsed = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        return False, f"invalid TOML ({exc}): {path}"
    if not isinstance(parsed.get("mcp_servers", {}).get("rea"), dict):
        return False, f"missing [mcp_servers.rea] in {path}"
    return True, f"ok ({path.name})"


def run_doctor() -> int:
    """Validate environment, dependencies, synced skills, no-voice rule, and native builds."""
    rows: list[tuple[str, str, str]] = []
    failed = False

    def record(status: str, item: str, detail: str) -> None:
        nonlocal failed
        if status == "FAIL":
            failed = True
        rows.append((status, item, detail))

    # 1. Python venv + packages
    if VENV_PYTHON.is_file():
        ver = subprocess.run(
            [str(VENV_PYTHON), "-c", "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}')"],
            capture_output=True,
            text=True,
        )
        ver_str = ver.stdout.strip() if ver.returncode == 0 else "unknown"
        if ver_str.startswith("3.12"):
            record("PASS", "venv python", f"{ver_str} ({VENV_PYTHON})")
        else:
            record("WARN", "venv python", f"expected 3.12.x, found {ver_str}")
        for pkg in ("numpy", "PIL", "yaml"):
            chk = subprocess.run(
                [str(VENV_PYTHON), "-c", f"import {pkg}"],
                capture_output=True,
                text=True,
            )
            record(
                "PASS" if chk.returncode == 0 else "FAIL",
                f"venv pkg {pkg}",
                "installed" if chk.returncode == 0 else "missing in .venv",
            )
    else:
        record("FAIL", "venv python", f"missing {VENV_PYTHON}")

    # 2. Core CLI / build tools
    for tool in ("git", "cmake"):
        found = shutil.which(tool)
        record("PASS" if found else "FAIL", f"tool {tool}", found or "not found in PATH")

    for bat_name in ("vcvars64.bat", "vcvars32.bat"):
        bat = _find_vs_vcvars(bat_name)
        record("PASS" if bat else "FAIL", f"vs {bat_name}", str(bat) if bat else "not found")

    # 3. Vendor manifest & repos
    ok, msg = _check_json_bom_free(vendor_manifest())
    record("PASS" if ok else "FAIL", "vendor/MANIFEST.json", msg)
    for repo in EXPECTED_VENDOR_REPOS:
        repo_path = VENDOR_DIR / repo
        has_git = (repo_path / ".git").exists()
        record("PASS" if has_git else "FAIL", f"vendor/{repo}", "present" if has_git else "missing (run scripts/setup_deps.ps1)")

    # 4. Skills present and mirrored identically
    for skill in EXPECTED_SKILLS:
        a_dir = SKILLS_DIR / skill
        c_dir = CLAUDE_SKILLS_DIR / skill
        if not (a_dir / "SKILL.md").is_file():
            record("FAIL", f"skill {skill}", f"missing {a_dir / 'SKILL.md'}")
            continue
        if not (c_dir / "SKILL.md").is_file():
            record("FAIL", f"skill mirror {skill}", f"missing {c_dir / 'SKILL.md'} (run scripts/sync_skills.ps1)")
            continue
        if _dir_tree_snapshot(a_dir) == _dir_tree_snapshot(c_dir):
            record("PASS", f"skill {skill}", "present & synced")
        else:
            record("FAIL", f"skill mirror {skill}", ".agents/skills and .claude/skills differ")

    # 5. Zero voice artifacts
    voice_hits: list[str] = []
    for base in (SKILLS_DIR, CLAUDE_SKILLS_DIR):
        if base.is_dir():
            for name in _BANNED_VOICE_NAMES:
                for match in base.rglob(name):
                    voice_hits.append(str(match.relative_to(REPO_ROOT)))
    record(
        "PASS" if not voice_hits else "FAIL",
        "no-voice hygiene",
        "clean (no voice/Whisper artifacts)" if not voice_hits else f"found: {', '.join(voice_hits)}",
    )

    # 6. Built native artifacts
    for arch in ("x64", "x86"):
        dll = xrsim_dll(arch)
        js = xrsim_runtime_json(arch)
        record("PASS" if dll.is_file() else "FAIL", f"xr-sim {arch} dll", str(dll) if dll.is_file() else "missing (run scripts/build_native.ps1)")
        ok_j, msg_j = _check_json_bom_free(js)
        record("PASS" if ok_j else "FAIL", f"xr-sim {arch} json", msg_j)

        tdll = xrtape_dll(arch)
        tjs = xrtape_manifest(arch)
        record("PASS" if tdll.is_file() else "FAIL", f"xr-tape {arch} dll", str(tdll) if tdll.is_file() else "missing (run scripts/build_native.ps1)")
        ok_t, msg_t = _check_json_bom_free(tjs)
        record("PASS" if ok_t else "FAIL", f"xr-tape {arch} json", msg_t)

    ref_exe = vrref_tests_exe()
    record(
        "PASS" if ref_exe.is_file() else "FAIL",
        "vrref_tests.exe",
        str(ref_exe) if ref_exe.is_file() else "missing (run scripts/build_native.ps1)",
    )

    # 7. Workspace MCP configs
    mcp_json = REPO_ROOT / ".mcp.json"
    ok_mcp, msg_mcp = _check_json_bom_free(mcp_json)
    if ok_mcp:
        try:
            mcp_data = json.loads(mcp_json.read_text(encoding="utf-8"))
            if not isinstance(mcp_data.get("mcpServers", {}).get("rea"), dict):
                ok_mcp, msg_mcp = False, "missing mcpServers.rea in .mcp.json"
        except Exception as exc:
            ok_mcp, msg_mcp = False, str(exc)
    record("PASS" if ok_mcp else "FAIL", "mcp .mcp.json", msg_mcp)

    codex_toml = REPO_ROOT / ".codex" / "config.toml"
    ok_cx, msg_cx = _check_toml_rea(codex_toml)
    record("PASS" if ok_cx else "FAIL", "mcp .codex/config.toml", msg_cx)

    # 8. External RE toolbox (tools.json -> e.g. D:\StaticHanHua\Tools)
    try:
        tb = inspect_toolbox()
        for t in tb["tools"]:
            status = "PASS" if t["available"] else "WARN"
            detail = t["path"] if t["available"] else f"missing: {', '.join(t['missing'])}"
            record(status, f"re-tool {t['name']}", detail)
    except Exception as exc:
        record("WARN", "re-toolbox tools.json", str(exc))

    # 9. Optional graphics/RE tools not in tools.json
    win_dir = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    sdk_64 = win_dir / "System32" / "d3d11_1sdklayers.dll"
    sdk_32 = win_dir / "SysWOW64" / "d3d11_1sdklayers.dll"
    if sdk_64.is_file() or sdk_32.is_file():
        archs = [a for a, p in (("x64", sdk_64), ("x86", sdk_32)) if p.is_file()]
        record("PASS", "D3D11 SDK Layers", f"installed ({', '.join(archs)}) — D3D11_CREATE_DEVICE_DEBUG ready")
    else:
        record("OPTIONAL", "D3D11 SDK Layers", "not installed (optional: Settings -> Optional Features -> Graphics Tools)")

    for opt_name, candidates in (
        ("GitHub CLI (gh)", ("gh",)),
        ("RenderDoc", ("renderdoccmd",)),
        ("apitrace", ("apitrace",)),
    ):
        found = next((shutil.which(c) for c in candidates if shutil.which(c)), None)
        record("OPTIONAL", f"tool {opt_name}", found or "not in PATH (optional)")

    col_w = max(len(r[1]) for r in rows)
    for status, item, detail in rows:
        print(f"[{status:<8}] {item:<{col_w}}  {detail}")
    print("VERDICT FAIL" if failed else "VERDICT PASS")
    return 1 if failed else 0


def run_verify_stereo(tool_name: str, extra_args: list[str]) -> int:
    """Dispatch a vr-mod-test-harness script via .venv Python and forward exit code."""
    if tool_name not in HARNESS_TOOLS:
        sys.stderr.write(
            f"ERROR: Unknown harness tool {tool_name!r}. Choose from: {', '.join(HARNESS_TOOLS)}\n"
        )
        return 2
    script = harness_script(tool_name)
    if not script.is_file():
        sys.stderr.write(f"ERROR: Harness script missing: {script}\n")
        return 2
    cmd = [str(python_exe()), str(script), *extra_args]
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(cmd, env=env)
    return proc.returncode


def run_verify_xr(
    trace_path: Path,
    expect_runtime: str | None = None,
    extra_args: Iterable[str] = (),
) -> int:
    """Run xr-tape's xrtape_check.py against a recorded .ndjson trace."""
    checker = xrtape_check_script()
    if not checker.is_file():
        sys.stderr.write(f"ERROR: xrtape_check.py missing: {checker}\n")
        return 2
    resolved = trace_path.resolve()
    if not resolved.is_file():
        sys.stderr.write(f"ERROR: Trace file not found: {resolved}\n")
        return 2
    cmd = [str(python_exe()), str(checker), str(resolved)]
    if expect_runtime:
        cmd.extend(["--expect-runtime", expect_runtime])
    cmd.extend(extra_args)
    proc = subprocess.run(cmd)
    return proc.returncode


def run_under_xrsim(
    exe: Path,
    app_args: list[str],
    arch: str = "auto",
    tape: bool = False,
    out_dir: Path | None = None,
    expect_runtime: str = "xr-sim",
    timeout_sec: int = 180,
    max_frames: int = 0,
    capture_frames: int = 0,
    run_check: bool = True,
) -> int:
    """Launch an executable under process-scoped xr-sim (and optionally xr-tape with guards)."""
    resolved_exe = exe.resolve()
    if not resolved_exe.is_file():
        sys.stderr.write(f"ERROR: Executable not found: {resolved_exe}\n")
        return 2

    exe_machine, exe_arch = read_pe_machine(resolved_exe)
    if arch == "auto":
        target_arch = exe_arch
    else:
        target_arch = arch
        if target_arch != exe_arch:
            sys.stderr.write(
                f"ERROR: Requested arch {target_arch!r}, but {resolved_exe.name} is {exe_arch!r}.\n"
            )
            return 2

    rt_json = xrsim_runtime_json(target_arch)
    ok_rt, msg_rt = _check_json_bom_free(rt_json)
    if not ok_rt or not xrsim_dll(target_arch).is_file():
        sys.stderr.write(f"ERROR: xr-sim ({target_arch}) not ready: {msg_rt}\n")
        return 2

    run_root = (out_dir.resolve() if out_dir else (REPO_ROOT / "runs" / "xrsim"))
    xrsim_state_dir = run_root / "xrsim"
    xrtape_dir = run_root / "xrtape"
    xrsim_state_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["XR_RUNTIME_JSON"] = str(rt_json)
    env["XRSIM_DIR"] = str(xrsim_state_dir)

    before_traces: set[Path] = set()
    if tape:
        # Guard 1: elevated shell disables OpenXR loader layer selection
        if is_process_elevated():
            sys.stderr.write(
                "ERROR: Refusing to run xr-tape from an elevated shell; "
                "the OpenXR loader ignores XR_API_LAYER_PATH/XR_ENABLE_API_LAYERS when elevated.\n"
            )
            return 2
        # Guard 2: layer PE machine must match target executable
        layer_dll = xrtape_dll(target_arch)
        layer_manifest = xrtape_manifest(target_arch)
        ok_lm, msg_lm = _check_json_bom_free(layer_manifest)
        if not ok_lm or not layer_dll.is_file():
            sys.stderr.write(f"ERROR: xr-tape ({target_arch}) not ready: {msg_lm}\n")
            return 2
        layer_machine, _ = read_pe_machine(layer_dll)
        if layer_machine != exe_machine:
            sys.stderr.write(
                f"ERROR: PE mismatch: layer is 0x{layer_machine:04X}, app is 0x{exe_machine:04X}.\n"
            )
            return 2

        xrtape_dir.mkdir(parents=True, exist_ok=True)
        before_traces = set(xrtape_dir.glob("*.ndjson"))
        env["XR_API_LAYER_PATH"] = str(xrtape_layer_dir(target_arch))
        env["XR_ENABLE_API_LAYERS"] = "XR_APILAYER_XRTAPE_recorder"
        env["XRTAPE_DIR"] = str(xrtape_dir)
        if max_frames > 0:
            env["XRTAPE_MAX_FRAMES"] = str(max_frames)
        if capture_frames > 0:
            env["XRTAPE_CAPTURE_FRAMES"] = str(capture_frames)

    cmd = [str(resolved_exe), *app_args]
    print(f"xr-sim ({target_arch}): running {resolved_exe.name} -> {run_root}")
    try:
        proc = subprocess.run(cmd, env=env, timeout=timeout_sec)
        app_rc = proc.returncode
    except subprocess.TimeoutExpired:
        sys.stderr.write(f"ERROR: Executable timed out after {timeout_sec}s: {resolved_exe}\n")
        return 2

    if not tape:
        print(f"xr-sim exit: {app_rc}")
        return app_rc

    # Guard 3: require a newly created trace with a valid header record
    after_traces = sorted(
        (p for p in xrtape_dir.glob("*.ndjson") if p not in before_traces),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not after_traces:
        sys.stderr.write(
            f"ERROR: App exited {app_rc} but xr-tape wrote NO new .ndjson trace in {xrtape_dir}.\n"
        )
        return 2

    trace = after_traces[0]
    try:
        first_line = trace.read_text(encoding="utf-8").splitlines()[0]
        header = json.loads(first_line)
    except Exception as exc:
        sys.stderr.write(f"ERROR: Could not parse header in trace {trace}: {exc}\n")
        return 2
    if not isinstance(header, dict) or header.get("r") != "header":
        sys.stderr.write(f"ERROR: Trace {trace} missing valid header record.\n")
        return 2

    print(f"xr-tape trace: {trace} (app exit {app_rc})")
    if run_check:
        check_rc = run_verify_xr(trace, expect_runtime=expect_runtime)
        return check_rc if check_rc != 0 else app_rc
    return app_rc
