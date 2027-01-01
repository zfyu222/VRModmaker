"""Automated locomotion-vector, eye-height baseline, and turning verifier for controls.jsonl.

Prevents silent QA blind spots that scalar distance or stereo-only image checks miss:
  - BUG-002 class: walking direction rotated 90 deg or frozen to body root after turning
    (e.g. Unity `Camera.main == null` when `Main Camera.enabled == false`).
  - BUG-003 class: standing VR camera height floating far above/below the original
    flat-screen camera (hardcoded offset or OpenXR LOCAL-space startup transient).

Expected per-tick fields in controls.jsonl:
  - frame, yaw, player_pos [x, y, z], stick_l [x, y], stick_r [x, y], verdict_errors
  - cam_fwd [x, z] (or [x, y, z]): actual world-space horizontal forward vector of VR camera
  - cam_y (float): actual VR camera world Y
  - orig_cam_y (float): expected flat-screen camera world Y (player_pos.y + orig_local_y)

Exit codes follow vr-mod-test-harness conventions:
  0 -> VERDICT PASS
  1 -> VERDICT FAIL
  2 -> VERDICT INCONCLUSIVE / ERROR
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any


def _norm2(x: float, z: float) -> tuple[float, float] | None:
    mag = math.hypot(x, z)
    if mag < 1e-6:
        return None
    return (x / mag, z / mag)


def _extract_cam_fwd_xz(row: dict[str, Any]) -> tuple[float, float] | None:
    cf = row.get("cam_fwd")
    if isinstance(cf, list):
        if len(cf) == 2:
            return _norm2(float(cf[0]), float(cf[1]))
        if len(cf) >= 3:
            return _norm2(float(cf[0]), float(cf[2]))
    return None


def _heading_deg(fx: float, fz: float) -> float:
    return math.degrees(math.atan2(fx, fz))


def _angle_diff_deg(a: float, b: float) -> float:
    d = (a - b + 180.0) % 360.0 - 180.0
    return abs(d)


def evaluate_controls_log(
    log_path: Path,
    *,
    min_walk_dot: float = 0.90,
    max_height_err: float = 0.15,
    min_heading_spread_deg: float = 45.0,
    require_turned_heading: bool = True,
    require_offcenter_turn: bool = False,
    min_offcenter_radius_m: float = 0.15,
    require_stationary_stability: bool = False,
    max_idle_pos_sway_m: float = 0.005,
    max_idle_rot_sway_deg: float = 0.25,
    handedness_swap_sticks: bool = False,
    settle_frame: int = 20,
) -> dict[str, Any]:
    """Evaluate controls.jsonl against locomotion-vector and eye-height contracts."""
    resolved = log_path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"controls.jsonl not found: {resolved}")

    raw_lines = [
        ln.strip()
        for ln in resolved.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        if ln.strip()
    ]
    checks: list[dict[str, str]] = []

    def add(status: str, name: str, detail: str) -> None:
        checks.append({"status": status, "name": name, "detail": detail})

    if not raw_lines:
        add("FAIL", "log_non_empty", "controls.jsonl is empty")
        return {
            "log_path": str(resolved),
            "rows": 0,
            "verdict": "FAIL",
            "exit_code": 1,
            "checks": checks,
        }

    rows: list[dict[str, Any]] = []
    for idx, ln in enumerate(raw_lines, 1):
        try:
            obj = json.loads(ln)
            if isinstance(obj, dict):
                rows.append(obj)
        except json.JSONDecodeError as exc:
            add("FAIL", "json_parse", f"line {idx} invalid JSON: {exc}")
            return {
                "log_path": str(resolved),
                "rows": len(rows),
                "verdict": "FAIL",
                "exit_code": 1,
                "checks": checks,
            }

    # 1. Zero explicit verdict_errors
    err_rows = [r for r in rows if int(r.get("verdict_errors", 0)) > 0]
    if err_rows:
        add("FAIL", "zero_verdict_errors", f"{len(err_rows)} row(s) reported verdict_errors > 0")
    else:
        add("PASS", "zero_verdict_errors", f"0 verdict_errors across {len(rows)} row(s)")

    # 2. Standing eye-height baseline alignment (BUG-003 guard)
    height_samples: list[float] = []
    max_abs_err = 0.0
    signed_worst = 0.0
    for idx_r, r in enumerate(rows):
        frame = int(r.get("frame", 0))
        if frame < settle_frame:
            continue
        if r.get("context") in ("final_train_ride", "ending_plaque"):
            continue
        # Exclude active stair/drop frames where stair eye-height smoothing is intentionally trailing player_pos.y
        if idx_r > 0:
            p_prev = rows[idx_r - 1].get("player_pos")
            p_cur = r.get("player_pos")
            if isinstance(p_prev, list) and isinstance(p_cur, list) and len(p_prev) >= 2 and len(p_cur) >= 2:
                if abs(float(p_cur[1]) - float(p_prev[1])) > 0.02:
                    continue
        cam_y = r.get("cam_y")
        orig_y = r.get("orig_cam_y")
        if cam_y is not None and orig_y is not None:
            diff = float(cam_y) - float(orig_y)
            height_samples.append(diff)
            if abs(diff) > max_abs_err:
                max_abs_err = abs(diff)
                signed_worst = diff

    if not height_samples:
        add(
            "INCONCLUSIVE",
            "standing_eye_height",
            "controls.jsonl missing cam_y / orig_cam_y baseline telemetry fields",
        )
    else:
        height_samples_sorted = sorted(abs(d) for d in height_samples)
        median_err = height_samples_sorted[len(height_samples_sorted) // 2]
        p95_err = height_samples_sorted[min(len(height_samples_sorted) - 1, int(len(height_samples_sorted) * 0.95))]
        if median_err <= max_height_err and p95_err <= max_height_err * 1.5:
            add(
                "PASS",
                "standing_eye_height",
                f"{len(height_samples)} settled tick(s): median |ΔY|={median_err:.3f}m, p95={p95_err:.3f}m, worst={signed_worst:+.3f}m (limit {max_height_err:.2f}m)",
            )
        else:
            add(
                "FAIL",
                "standing_eye_height",
                f"eye height deviates from original flat camera: median |ΔY|={median_err:.3f}m, p95={p95_err:.3f}m, worst={signed_worst:+.3f}m (limit {max_height_err:.2f}m)",
            )

    # 3. Multi-heading locomotion vector alignment (BUG-002 guard)
    move_key = "stick_r" if handedness_swap_sticks else "stick_l"
    turn_key = "stick_l" if handedness_swap_sticks else "stick_r"

    has_cam_fwd = any(_extract_cam_fwd_xz(r) is not None for r in rows)
    walk_dots: list[float] = []
    walk_headings: list[float] = []
    worst_sample: str = ""
    worst_dot = 2.0

    for i in range(1, len(rows)):
        prev_r = rows[i - 1]
        cur_r = rows[i]
        if cur_r.get("context") not in (None, "exploration", "npc_dialogue"):
            continue
        p0 = prev_r.get("player_pos")
        p1 = cur_r.get("player_pos")
        st = cur_r.get(move_key)
        fwd = _extract_cam_fwd_xz(cur_r)
        if not (isinstance(p0, list) and isinstance(p1, list) and isinstance(st, list) and fwd):
            continue
        if len(p0) < 3 or len(p1) < 3 or len(st) < 2:
            continue
        sx, sy = float(st[0]), float(st[1])
        smag = math.hypot(sx, sy)
        if smag < 0.50:
            continue
        dx = float(p1[0]) - float(p0[0])
        dz = float(p1[2]) - float(p0[2])
        dist = math.hypot(dx, dz)
        # Skip tiny acceleration ticks and teleport/warp jumps (>2.5m per sample)
        if dist < 0.08 or dist > 2.5:
            continue

        # Unity LH horizontal right = Cross(Up(0,1,0), Fwd(fx,0,fz)) = (+fz, -fx)
        fx, fz = fwd
        rx, rz = fz, -fx
        exp = _norm2(fx * sy + rx * sx, fz * sy + rz * sx)
        disp = _norm2(dx, dz)
        if not exp or not disp:
            continue

        dot = disp[0] * exp[0] + disp[1] * exp[1]
        walk_dots.append(dot)
        hdg = _heading_deg(fx, fz)
        walk_headings.append(hdg)
        if dot < worst_dot:
            worst_dot = dot
            ang = math.degrees(math.acos(max(-1.0, min(1.0, dot))))
            worst_sample = (
                f"frame={cur_r.get('frame')} hdg={hdg:.1f}deg stick=[{sx:+.2f},{sy:+.2f}] "
                f"dot={dot:.3f} (err={ang:.1f}deg)"
            )

    if not has_cam_fwd:
        add(
            "INCONCLUSIVE",
            "walk_heading_alignment",
            "controls.jsonl missing cam_fwd telemetry field",
        )
    elif not walk_dots:
        add(
            "INCONCLUSIVE",
            "walk_heading_alignment",
            "no sustained smooth-walk samples (stick >= 0.50, disp 0.08..2.5m) found",
        )
    else:
        sorted_dots = sorted(walk_dots)
        median_dot = sorted_dots[len(sorted_dots) // 2]
        bad_ticks = sum(1 for d in walk_dots if d < min_walk_dot)
        bad_ratio = bad_ticks / len(walk_dots)
        if median_dot >= min_walk_dot and bad_ratio <= 0.25:
            add(
                "PASS",
                "walk_heading_alignment",
                f"{len(walk_dots)} walk sample(s): median dot={median_dot:.3f}, worst={worst_dot:.3f} (min {min_walk_dot:.2f})",
            )
        else:
            add(
                "FAIL",
                "walk_heading_alignment",
                f"walking direction misaligned ({bad_ticks}/{len(walk_dots)} bad, median dot={median_dot:.3f}, worst: {worst_sample})",
            )

        # Check heading spread across walk samples (ensures walking was tested AFTER turning!)
        max_spread = 0.0
        for a in walk_headings:
            for b in walk_headings:
                diff = _angle_diff_deg(a, b)
                if diff > max_spread:
                    max_spread = diff
        if max_spread >= min_heading_spread_deg:
            add(
                "PASS",
                "walk_tested_across_turns",
                f"walking verified across {max_spread:.1f}deg heading spread (min {min_heading_spread_deg:.0f}deg)",
            )
        elif require_turned_heading:
            add(
                "FAIL",
                "walk_tested_across_turns",
                f"walking only tested across {max_spread:.1f}deg heading spread (< {min_heading_spread_deg:.0f}deg); turn >=90deg and walk again to rule out body-locked movement",
            )
        else:
            add(
                "SKIP",
                "walk_tested_across_turns",
                f"heading spread {max_spread:.1f}deg (not required by flags)",
            )

    # 4. Turning responsiveness (if turn stick was deflected)
    turn_events = 0
    turn_responded = 0
    for i in range(1, len(rows)):
        st_r = rows[i].get(turn_key)
        if not (isinstance(st_r, list) and len(st_r) >= 2):
            continue
        tx = float(st_r[0])
        if abs(tx) < 0.70:
            continue
        turn_events += 1
        y0 = float(rows[i - 1].get("yaw", 0.0))
        y1 = float(rows[i].get("yaw", 0.0))
        dy = y1 - y0
        if (tx > 0 and dy > 1.0) or (tx < 0 and dy < -1.0):
            turn_responded += 1

    if turn_events > 0:
        if turn_responded > 0:
            add("PASS", "turn_stick_response", f"{turn_responded}/{turn_events} turn deflection tick(s) rotated playspace yaw in matching direction")
        else:
            add("FAIL", "turn_stick_response", f"{turn_events} turn stick deflection(s) produced 0 matching yaw changes")
    else:
        add("SKIP", "turn_stick_response", "no strong turn-stick deflection ticks in log")

    # 5. Pure in-place turning check (BUG-004 guard: turning must not swing camera in an arc!)
    turn_shift_samples: list[float] = []
    turn_hmd_radii: list[float] = []
    worst_turn_shift = 0.0
    worst_turn_info = ""
    has_cam_pos = any(isinstance(r.get("cam_pos"), list) and len(r.get("cam_pos")) >= 3 for r in rows)
    for i in range(1, len(rows)):
        r0, r1 = rows[i - 1], rows[i]
        dyaw = abs(float(r1.get("yaw", 0.0)) - float(r0.get("yaw", 0.0)))
        if dyaw < 10.0:
            continue
        # Only inspect pure turn ticks where the player is not walking or teleporting
        st_m = r1.get(move_key)
        p0, p1 = r0.get("player_pos"), r1.get("player_pos")
        cp0, cp1 = r0.get("cam_pos"), r1.get("cam_pos")
        if not (isinstance(p0, list) and isinstance(p1, list) and isinstance(cp0, list) and isinstance(cp1, list)):
            continue
        if isinstance(st_m, list) and len(st_m) >= 2 and math.hypot(float(st_m[0]), float(st_m[1])) >= 0.15:
            continue
        player_dp = math.hypot(float(p1[0]) - float(p0[0]), float(p1[2]) - float(p0[2]))
        if player_dp > 0.03:
            continue
        # Subtract real physical head step in HMD local space if available, or measure total XZ shift
        cam_dx = float(cp1[0]) - float(cp0[0])
        cam_dz = float(cp1[2]) - float(cp0[2])
        cam_shift = math.hypot(cam_dx, cam_dz)
        h0, h1 = r0.get("hmd_pos"), r1.get("hmd_pos")
        phys_step = 0.0
        if isinstance(h0, list) and isinstance(h1, list) and len(h0) >= 3 and len(h1) >= 3:
            phys_step = math.hypot(float(h1[0]) - float(h0[0]), float(h1[2]) - float(h0[2]))
            turn_hmd_radii.append(math.hypot(float(h1[0]), float(h1[2])))
        excess = max(0.0, cam_shift - phys_step)
        turn_shift_samples.append(excess)
        if excess > worst_turn_shift:
            worst_turn_shift = excess
            worst_turn_info = f"frame={r1.get('frame')} dyaw={dyaw:.1f}deg excess_xz={excess:.3f}m"

    max_hmd_r = max(turn_hmd_radii) if turn_hmd_radii else 0.0
    if turn_shift_samples:
        if worst_turn_shift <= 0.08:
            add(
                "PASS",
                "turn_zero_translation",
                f"{len(turn_shift_samples)} stationary turn(s): max excess head XZ shift={worst_turn_shift:.3f}m, max hmd_xz_r={max_hmd_r:.3f}m (limit 0.08m)",
            )
        else:
            add(
                "FAIL",
                "turn_zero_translation",
                f"turning translated head horizontally ({worst_turn_info}, limit 0.08m — check yaw pivot math!)",
            )
        if require_offcenter_turn:
            if max_hmd_r >= min_offcenter_radius_m:
                add(
                    "PASS",
                    "turn_offcenter_coverage",
                    f"off-center stationary turn verified (max hmd_xz_r={max_hmd_r:.3f}m >= {min_offcenter_radius_m:.2f}m)",
                )
            else:
                add(
                    "FAIL",
                    "turn_offcenter_coverage",
                    f"stationary turns only tested near origin (max hmd_xz_r={max_hmd_r:.3f}m < {min_offcenter_radius_m:.2f}m); test turning with off-center roomscale HMD offset to catch arc-swing bugs!",
                )
    elif require_offcenter_turn:
        add(
            "FAIL",
            "turn_offcenter_coverage",
            "--require-offcenter-turn set, but no stationary turn ticks with cam_pos/hmd_pos were recorded",
        )
    elif has_cam_pos:
        add("SKIP", "turn_zero_translation", "no stationary turn ticks found")
    else:
        add("SKIP", "turn_zero_translation", "controls.jsonl does not emit cam_pos yet")

    # 6. Stationary idle zero-sway check (Three-State VR Camera & Comfort Law State 1/2: when HMD & sticks are still
    #    in non-forced 3D VR, NO game mechanism — CameraShake, breathing bone sway, headbob, headache wobble — may move/rotate the camera!)
    def _is_still_3d_pair(r0: dict[str, Any], r1: dict[str, Any]) -> bool:
        if int(r0.get("frame", 0)) < settle_frame or int(r1.get("frame", 0)) < settle_frame:
            return False
        if r0.get("cinema_2d") or r1.get("cinema_2d"):
            return False
        ctx0, ctx1 = r0.get("context"), r1.get("context")
        if ctx0 not in (None, "exploration", "npc_dialogue", "seated_free_look") or ctx1 != ctx0:
            return False
        for k in (move_key, turn_key):
            s0, s1 = r0.get(k), r1.get(k)
            if isinstance(s0, list) and len(s0) >= 2 and math.hypot(float(s0[0]), float(s0[1])) >= 0.05:
                return False
            if isinstance(s1, list) and len(s1) >= 2 and math.hypot(float(s1[0]), float(s1[1])) >= 0.05:
                return False
        if abs(float(r1.get("yaw", 0.0)) - float(r0.get("yaw", 0.0))) > 0.05:
            return False
        p0, p1 = r0.get("player_pos"), r1.get("player_pos")
        if isinstance(p0, list) and isinstance(p1, list) and len(p0) >= 3 and len(p1) >= 3:
            if math.sqrt(sum((float(p1[j]) - float(p0[j])) ** 2 for j in range(3))) > 0.002:
                return False
        h0, h1 = r0.get("hmd_pos"), r1.get("hmd_pos")
        if isinstance(h0, list) and isinstance(h1, list) and len(h0) >= 3 and len(h1) >= 3:
            if math.sqrt(sum((float(h1[j]) - float(h0[j])) ** 2 for j in range(3))) > 0.002:
                return False
        hr0, hr1 = r0.get("hmd_rot"), r1.get("hmd_rot")
        if isinstance(hr0, list) and isinstance(hr1, list) and len(hr0) >= 3 and len(hr1) >= 3:
            if max(_angle_diff_deg(float(hr1[j]), float(hr0[j])) for j in range(3)) > 0.05:
                return False
        return True

    idle_bursts: list[list[dict[str, Any]]] = []
    cur_burst: list[dict[str, Any]] = []
    for i in range(1, len(rows)):
        if _is_still_3d_pair(rows[i - 1], rows[i]):
            if not cur_burst:
                cur_burst.append(rows[i - 1])
            cur_burst.append(rows[i])
        else:
            if len(cur_burst) >= 5:
                idle_bursts.append(cur_burst)
            cur_burst = []
    if len(cur_burst) >= 5:
        idle_bursts.append(cur_burst)

    if idle_bursts:
        max_pos_sway = 0.0
        max_rot_sway = 0.0
        worst_idle_info = ""
        idle_tick_count = 0
        for burst in idle_bursts:
            idle_tick_count += len(burst)
            # Peak-to-peak position drift (relative to burst start, subtracting any micro HMD drift)
            cp_ref = burst[0].get("cam_pos")
            hp_ref = burst[0].get("hmd_pos")
            cr_ref = burst[0].get("cam_rot")
            fwd_ref = _extract_cam_fwd_xz(burst[0])
            for r in burst[1:]:
                cp = r.get("cam_pos")
                if isinstance(cp_ref, list) and isinstance(cp, list) and len(cp_ref) >= 3 and len(cp) >= 3:
                    raw_d = math.sqrt(sum((float(cp[j]) - float(cp_ref[j])) ** 2 for j in range(3)))
                    hp = r.get("hmd_pos")
                    hmd_d = 0.0
                    if isinstance(hp_ref, list) and isinstance(hp, list) and len(hp_ref) >= 3 and len(hp) >= 3:
                        hmd_d = math.sqrt(sum((float(hp[j]) - float(hp_ref[j])) ** 2 for j in range(3)))
                    sway_m = max(0.0, raw_d - hmd_d)
                    if sway_m > max_pos_sway:
                        max_pos_sway = sway_m
                        worst_idle_info = f"frame={r.get('frame')} pos_sway={sway_m*100.0:.2f}cm"
                cr = r.get("cam_rot")
                if isinstance(cr_ref, list) and isinstance(cr, list) and len(cr_ref) >= 3 and len(cr) >= 3:
                    rot_d = max(_angle_diff_deg(float(cr[j]), float(cr_ref[j])) for j in range(3))
                    if rot_d > max_rot_sway:
                        max_rot_sway = rot_d
                        worst_idle_info = f"frame={r.get('frame')} rot_sway={rot_d:.2f}deg"
                elif fwd_ref is not None:
                    fwd_cur = _extract_cam_fwd_xz(r)
                    if fwd_cur is not None:
                        dot_f = max(-1.0, min(1.0, fwd_ref[0] * fwd_cur[0] + fwd_ref[1] * fwd_cur[1]))
                        ang_f = math.degrees(math.acos(dot_f))
                        if ang_f > max_rot_sway:
                            max_rot_sway = ang_f
                            worst_idle_info = f"frame={r.get('frame')} fwd_sway={ang_f:.2f}deg"

        if max_pos_sway <= max_idle_pos_sway_m and max_rot_sway <= max_idle_rot_sway_deg:
            add(
                "PASS",
                "stationary_camera_zero_sway",
                f"{len(idle_bursts)} idle window(s) ({idle_tick_count} ticks): max pos_sway={max_pos_sway*100.0:.2f}cm (limit {max_idle_pos_sway_m*100.0:.2f}cm), max rot_sway={max_rot_sway:.2f}deg (limit {max_idle_rot_sway_deg:.2f}deg)",
            )
        else:
            add(
                "FAIL",
                "stationary_camera_zero_sway",
                f"non-forced 3D camera wobbled while player/HMD were still ({worst_idle_info}; pos={max_pos_sway*100.0:.2f}cm limit {max_idle_pos_sway_m*100.0:.2f}cm, rot={max_rot_sway:.2f}deg limit {max_idle_rot_sway_deg:.2f}deg — strip CameraShake/breathing/headbob!)",
            )
    elif require_stationary_stability:
        add(
            "FAIL",
            "stationary_camera_zero_sway",
            "--require-stationary-stability set, but no stationary 3D idle window (>=5 consecutive still ticks) was recorded",
        )
    else:
        add("SKIP", "stationary_camera_zero_sway", "no >=5-tick stationary idle window found")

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
        "rows": len(rows),
        "verdict": verdict,
        "exit_code": code,
        "checks": checks,
    }


def format_controls_report(report: dict[str, Any]) -> str:
    """Format a compact verdict-first controls verification report."""
    lines = [
        f"verify-controls: {report['log_path']} (rows={report['rows']})",
    ]
    for c in report["checks"]:
        lines.append(f"  {c['status']:<12} {c['name']:<30} {c['detail']}")
    lines.append(f"VERDICT {report['verdict']}")
    return "\n".join(lines)
