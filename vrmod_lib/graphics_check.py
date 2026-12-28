"""Real-runtime graphics & thread-safety contract verifier for OpenXR bridge logs.

Catches driver-level traps that lightweight simulators like xr-sim do not trigger
on their own (e.g., passing a D3D11_CREATE_DEVICE_SINGLETHREADED engine device
into xrCreateSession, missing ID3D10Multithread/ID3D11Multithread protection,
adapter LUID mismatch, D3D11 Debug Layer errors, or concurrency-probe faults).

Exit codes follow vr-mod-test-harness conventions:
  0 -> VERDICT PASS
  1 -> VERDICT FAIL
  2 -> VERDICT INCONCLUSIVE / ERROR
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


_RE_UNITY_SINGLE = re.compile(
    r"(?:Unity\s+)?D3D11\s+device\s+creation\s+flags:.*SINGLETHREADED\s*=\s*([01])",
    re.IGNORECASE,
)
_RE_DEDICATED_XR = re.compile(
    r"Dedicated\s+xrDevice\s+created:.*SINGLETHREADED\s*=\s*([01])",
    re.IGNORECASE,
)
_RE_WARN_SINGLE = re.compile(
    r"D3D11_CREATE_DEVICE_SINGLETHREADED\s+is\s+set",
    re.IGNORECASE,
)
_RE_MT_AFTER = re.compile(
    r"(?:xrDevice|xrContext|D3D11|device|context)?\s*MultithreadProtected\s*:\s*(?:before\s*=\s*[01]\s*->\s*after\s*=\s*([01])|([01]))",
    re.IGNORECASE,
)
_RE_MT_FAIL = re.compile(
    r"QueryInterface\s*\(\s*ID3D1[01]Multithread\s*\).*failed",
    re.IGNORECASE,
)
_RE_LUID_MATCH = re.compile(
    r"adapterLuid\s*=.*match\s*=\s*([01])",
    re.IGNORECASE,
)
_RE_SHARED_BRIDGE = re.compile(
    r"SharedEyeBridge\[(\d+)\]\s+created:.*keyedMutex\s*=\s*([01])",
    re.IGNORECASE,
)
_RE_KEYED_MUTEX_WARN = re.compile(
    r"(?:AcquireSync|ReleaseSync).*(?:failed|timeout|timed\s*out)",
    re.IGNORECASE,
)
_RE_DEBUG_LAYER_ACTIVE = re.compile(
    r"D3D11\s+Debug\s+Layer\s+(?:enabled|active|initialized)",
    re.IGNORECASE,
)
_RE_DEBUG_LAYER_ERR = re.compile(
    r"D3D11\s+(?:ERROR|CORRUPTION)\b",
    re.IGNORECASE,
)
_RE_CONCURRENCY_PROBE_ACTIVE = re.compile(
    r"Concurrency\s*probe\s+(?:started|enabled|active|passed|completed)",
    re.IGNORECASE,
)
_RE_CONCURRENCY_PROBE_ERR = re.compile(
    r"Concurrency\s*probe\s+(?:FAILED|ERROR)",
    re.IGNORECASE,
)
_RE_RTV_FAIL = re.compile(
    r"CreateRenderTargetView\s+failed",
    re.IGNORECASE,
)
_RE_FIRST_FRAME = re.compile(
    r"First\s+frame\s+submitted\s+successfully",
    re.IGNORECASE,
)
_RE_BRIDGE_ERROR = re.compile(
    r"\]\s*ERROR:",
    re.IGNORECASE,
)
_RE_SWAPCHAIN_CREATED = re.compile(
    r"Swapchain\[(\d+)\]\s+created\s+(\d+)\s+RTV",
    re.IGNORECASE,
)
_RE_D3D11_HINT = re.compile(
    r"\b(?:D3D11|DXGI|xrDevice|ID3D1[01])\b",
    re.IGNORECASE,
)
_RE_BLIT_FMT = re.compile(
    r"Blitter\s+SRV/RTV\s+format\s+pairing:\s*srcTexFmt=(\d+)\s+srcSrvFmt=(\d+)\s+dstTexFmt=(\d+)\s+dstRtvFmt=(\d+)\s+dstIsSrgb=([01])",
    re.IGNORECASE,
)
_RE_FREE_VAS_MB = re.compile(
    r"(?:free[_\s]?vas(?:_mb)?|free\s+virtual\s+address\s+space)\s*[:=]\s*(\d+(?:\.\d+)?)\s*(?:MB|MiB)?",
    re.IGNORECASE,
)


def evaluate_bridge_log(
    log_path: Path,
    *,
    require_api: str = "auto",
    require_debug_layer: bool = False,
    require_concurrency_probe: bool = False,
    require_srgb_parity: bool = False,
    min_free_vas_mb: float = 512.0,
) -> dict[str, Any]:
    """Evaluate a native OpenXR bridge log against real-runtime graphics contracts."""
    resolved = log_path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Bridge log not found: {resolved}")

    text = resolved.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    checks: list[dict[str, str]] = []

    def add(status: str, name: str, detail: str) -> None:
        checks.append({"status": status, "name": name, "detail": detail})

    if not lines:
        add("FAIL", "log_non_empty", "bridge log is empty")
        return {
            "log_path": str(resolved),
            "api": require_api,
            "verdict": "FAIL",
            "exit_code": 1,
            "checks": checks,
        }

    detected_api = require_api.lower()
    if detected_api == "auto":
        if _RE_D3D11_HINT.search(text):
            detected_api = "d3d11"
        elif re.search(r"\bD3D12\b", text, re.IGNORECASE):
            detected_api = "d3d12"
        elif re.search(r"\bVulkan\b|\bVkDevice\b", text, re.IGNORECASE):
            detected_api = "vulkan"
        else:
            detected_api = "unknown"

    # 1. Fatal bridge errors
    err_lines = [ln.strip() for ln in lines if _RE_BRIDGE_ERROR.search(ln)]
    if err_lines:
        add("FAIL", "no_bridge_errors", f"{len(err_lines)} ERROR line(s): {err_lines[0][:140]}")
    else:
        add("PASS", "no_bridge_errors", "0 fatal bridge ERROR lines")

    # 2. D3D11-specific real-runtime safety checks
    if detected_api == "d3d11":
        dedicated_matches = _RE_DEDICATED_XR.findall(text)
        unity_single_matches = _RE_UNITY_SINGLE.findall(text)
        warn_single = bool(_RE_WARN_SINGLE.search(text))

        # Determine SINGLETHREADED state of the device actually bound to OpenXR
        if dedicated_matches:
            xr_single = dedicated_matches[-1]
            if xr_single == "0":
                add(
                    "PASS",
                    "xr_device_not_singlethreaded",
                    "dedicated xrDevice has SINGLETHREADED=0 (game device isolated)",
                )
            else:
                add(
                    "FAIL",
                    "xr_device_not_singlethreaded",
                    "dedicated xrDevice reported SINGLETHREADED=1",
                )
        elif unity_single_matches:
            # No dedicated xrDevice -> the game's device itself was bound to OpenXR
            if unity_single_matches[-1] == "0" and not warn_single:
                add(
                    "PASS",
                    "xr_device_not_singlethreaded",
                    "bound D3D11 device reported SINGLETHREADED=0",
                )
            else:
                add(
                    "FAIL",
                    "xr_device_not_singlethreaded",
                    "bound D3D11 device has D3D11_CREATE_DEVICE_SINGLETHREADED=1 (must isolate with dedicated multithreaded xrDevice)",
                )
        elif warn_single:
            add(
                "FAIL",
                "xr_device_not_singlethreaded",
                "D3D11_CREATE_DEVICE_SINGLETHREADED warning logged with no dedicated xrDevice",
            )
        else:
            add(
                "INCONCLUSIVE",
                "xr_device_not_singlethreaded",
                "log does not report D3D11 device creation flags / SINGLETHREADED status",
            )

        # Multithread protection check on OpenXR-bound device
        mt_values = [m[0] or m[1] for m in _RE_MT_AFTER.findall(text)]
        mt_failed = bool(_RE_MT_FAIL.search(text))
        if mt_values and mt_values[-1] == "1":
            add(
                "PASS",
                "xr_multithread_protected",
                "ID3D10Multithread/ID3D11Multithread protection confirmed enabled (after=1)",
            )
        elif mt_failed or (mt_values and mt_values[-1] == "0"):
            add(
                "FAIL",
                "xr_multithread_protected",
                "ID3D10Multithread/ID3D11Multithread protection FAILED or remained 0 on OpenXR device",
            )
        else:
            add(
                "INCONCLUSIVE",
                "xr_multithread_protected",
                "log does not report MultithreadProtected state",
            )

        # Adapter LUID check
        luid_matches = _RE_LUID_MATCH.findall(text)
        if luid_matches:
            if all(m == "1" for m in luid_matches):
                add("PASS", "adapter_luid_match", "OpenXR graphics requirements adapterLuid matches game GPU")
            else:
                add("FAIL", "adapter_luid_match", "adapterLuid mismatch between game GPU and OpenXR requirements")
        else:
            add("SKIP", "adapter_luid_match", "no adapterLuid comparison logged")

        # Shared cross-device eye bridge check (required when dedicated xrDevice is used)
        shared_matches = _RE_SHARED_BRIDGE.findall(text)
        km_warns = [ln.strip() for ln in lines if _RE_KEYED_MUTEX_WARN.search(ln)]
        if dedicated_matches:
            eyes_seen = {int(e) for e, _ in shared_matches}
            if {0, 1}.issubset(eyes_seen) and not km_warns:
                km_flags = [k for _, k in shared_matches[-2:]]
                add(
                    "PASS",
                    "shared_eye_bridge",
                    f"both eyes transferred via SharedEyeBridge (keyedMutex={','.join(km_flags)})",
                )
            elif km_warns:
                add("FAIL", "shared_eye_bridge", f"keyed mutex sync error: {km_warns[0][:140]}")
            else:
                add(
                    "FAIL",
                    "shared_eye_bridge",
                    f"dedicated xrDevice active but SharedEyeBridge missing eyes (seen={sorted(eyes_seen)})",
                )
        else:
            add("SKIP", "shared_eye_bridge", "single-device path (no SharedEyeBridge needed)")

        # Swapchain SRV/RTV sRGB parity check (catches double-gamma on TYPELESS real-runtime swapchains!)
        blit_matches = _RE_BLIT_FMT.findall(text)
        if blit_matches:
            src_tex, src_srv, dst_tex, dst_rtv, dst_srgb = (int(x) for x in blit_matches[-1])
            srgb_fmts = {29, 91}  # R8G8B8A8_UNORM_SRGB, B8G8R8A8_UNORM_SRGB
            typeless_or_srgb = {27, 29, 90, 91}  # R8G8B8A8_TYPELESS/SRGB, B8G8R8A8_TYPELESS/SRGB
            if dst_rtv in srgb_fmts and src_tex in typeless_or_srgb:
                if src_srv in srgb_fmts and dst_srgb == 1:
                    add(
                        "PASS",
                        "srgb_blit_parity",
                        f"sRGB blit parity intact (srcTex={src_tex}->srv={src_srv}, dstTex={dst_tex}->rtv={dst_rtv}, dstIsSrgb=1)",
                    )
                else:
                    add(
                        "FAIL",
                        "srgb_blit_parity",
                        f"DOUBLE-GAMMA HAZARD: dstRtvFmt={dst_rtv} is sRGB (dstTex={dst_tex}) but srcSrvFmt={src_srv} / dstIsSrgb={dst_srgb} (derive dstIsSrgb from dstRtv->GetDesc(), NOT dstTex->GetDesc()!)",
                    )
            else:
                add(
                    "PASS",
                    "srgb_blit_parity",
                    f"format pairing logged (srcTex={src_tex}->srv={src_srv}, dstTex={dst_tex}->rtv={dst_rtv}, dstIsSrgb={dst_srgb})",
                )
        elif require_srgb_parity:
            add(
                "FAIL",
                "srgb_blit_parity",
                "--require-srgb-parity/--strict-real-runtime set, but no 'Blitter SRV/RTV format pairing' line logged",
            )
        else:
            add("SKIP", "srgb_blit_parity", "no Blitter SRV/RTV format pairing line logged")

    # 2b. Optional 32-bit VAS headroom check
    vas_vals = [float(m) for m in _RE_FREE_VAS_MB.findall(text)]
    if vas_vals:
        min_vas = min(vas_vals)
        if min_vas >= min_free_vas_mb:
            add("PASS", "vas_headroom", f"min free VAS={min_vas:.0f} MB (limit {min_free_vas_mb:.0f} MB)")
        else:
            add("FAIL", "vas_headroom", f"low 32-bit VAS headroom: min free VAS={min_vas:.0f} MB (< {min_free_vas_mb:.0f} MB)")

    # 3. D3D11 Debug Layer error scan
    dbg_errs = [ln.strip() for ln in lines if _RE_DEBUG_LAYER_ERR.search(ln)]
    dbg_active = bool(_RE_DEBUG_LAYER_ACTIVE.search(text))
    if dbg_errs:
        add("FAIL", "d3d11_debug_layer", f"{len(dbg_errs)} D3D11 ERROR/CORRUPTION line(s): {dbg_errs[0][:140]}")
    elif require_debug_layer and not dbg_active:
        add("FAIL", "d3d11_debug_layer", "--require-debug-layer set, but log shows no D3D11 Debug Layer activation")
    elif dbg_active:
        add("PASS", "d3d11_debug_layer", "D3D11 Debug Layer active with 0 ERROR/CORRUPTION messages")
    else:
        add("SKIP", "d3d11_debug_layer", "D3D11 Debug Layer not enabled in this run (0 errors seen)")

    # 4. Concurrency probe check
    probe_errs = [ln.strip() for ln in lines if _RE_CONCURRENCY_PROBE_ERR.search(ln)]
    probe_active = bool(_RE_CONCURRENCY_PROBE_ACTIVE.search(text))
    if probe_errs:
        add("FAIL", "concurrency_probe", f"concurrency probe failed: {probe_errs[0][:140]}")
    elif require_concurrency_probe and not probe_active:
        add("FAIL", "concurrency_probe", "--require-concurrency-probe set, but probe did not run")
    elif probe_active:
        add("PASS", "concurrency_probe", "background concurrency probe passed with 0 errors")
    else:
        add("SKIP", "concurrency_probe", "concurrency probe not enabled in this run")

    # 5. Swapchain RTV creation & first frame submit
    rtv_fails = [ln.strip() for ln in lines if _RE_RTV_FAIL.search(ln)]
    sw_created = _RE_SWAPCHAIN_CREATED.findall(text)
    if rtv_fails:
        add("FAIL", "swapchain_rtvs", f"CreateRenderTargetView failed: {rtv_fails[0][:140]}")
    elif sw_created:
        add("PASS", "swapchain_rtvs", f"{len(sw_created)} swapchain RTV set(s) created cleanly")
    else:
        add("SKIP", "swapchain_rtvs", "no explicit swapchain RTV creation log lines")

    if _RE_FIRST_FRAME.search(text):
        add("PASS", "first_frame_submitted", "first stereo frame submitted cleanly")
    else:
        add("INCONCLUSIVE", "first_frame_submitted", "missing 'First frame submitted successfully' milestone")

    has_fail = any(c["status"] == "FAIL" for c in checks)
    has_inc = any(c["status"] == "INCONCLUSIVE" for c in checks)
    if has_fail:
        verdict, code = "FAIL", 1
    elif has_inc:
        verdict, code = "INCONCLUSIVE", 2
    else:
        verdict, code = "PASS", 0

    return {
        "log_path": str(resolved),
        "api": detected_api,
        "verdict": verdict,
        "exit_code": code,
        "checks": checks,
    }


def format_graphics_report(report: dict[str, Any]) -> str:
    """Format a compact verdict-first report matching vr-mod-test-harness style."""
    lines = [
        f"verify-graphics: {report['log_path']} (api={report['api']})",
    ]
    for c in report["checks"]:
        lines.append(f"  {c['status']:<12} {c['name']:<30} {c['detail']}")
    lines.append(f"VERDICT {report['verdict']}")
    return "\n".join(lines)
