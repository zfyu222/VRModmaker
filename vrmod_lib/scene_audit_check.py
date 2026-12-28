"""Scene-wide asset sweep, trigger-mechanism coverage, hand-symmetry, and visual-capture gate.

Eliminates the "happy-path sampling" blind spots discovered during real headset playtests:
  - BUG-006 class: static-batched collectibles or off-center pivots claiming physical VR grab
    without a verified non-static movable visual proxy (empty-hand miming).
  - BUG-007 class: right-hand-only testing or body-attached pockets (chest/hip) stealing Grip
    from a hand focused on a world interactable.
  - BUG-008 class: sampling 1 proximity NPC while leaving an entire trigger family (e.g.
    Unity OnMouseOver / PlayMaker MOUSE OVER broken by Main Camera.enabled == false) untested,
    or local-space negative-scale text scrims occluding floating dialogue text.

Exit codes follow vr-mod-test-harness conventions:
  0 -> VERDICT PASS
  1 -> VERDICT FAIL
  2 -> VERDICT INCONCLUSIVE / ERROR
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _resolve_capture_path(raw: str, base_dir: Path) -> Path:
    p = Path(raw)
    if p.is_absolute():
        return p
    rel_to_audit = (base_dir / p).resolve()
    if rel_to_audit.exists():
        return rel_to_audit
    return p.resolve()


def evaluate_scene_audit(
    audit_path: Path,
    *,
    e2e_path: Path | None = None,
    max_unproxied_pivot_m: float = 0.25,
    require_visual_captures: bool = False,
    require_6dof_decoupling: bool = False,
) -> dict[str, Any]:
    """Evaluate a game-agnostic scene_audit.json (and optional e2e_results.json)."""
    resolved = audit_path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Scene audit file not found: {resolved}")

    data = json.loads(resolved.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"Scene audit JSON root must be an object: {resolved}")

    checks: list[dict[str, str]] = []

    def add(status: str, name: str, detail: str) -> None:
        checks.append({"status": status, "name": name, "detail": detail})

    # 1. Collectible / interactable visual-hold & static-batch sweep (BUG-006 guard)
    collectibles = data.get("collectibles")
    if isinstance(collectibles, list) and collectibles:
        bad_families: list[str] = []
        checked_families = 0
        fallback_families = 0
        for item in collectibles:
            if not isinstance(item, dict):
                continue
            fam = str(item.get("family", "unknown"))
            total = int(item.get("total", 0))
            if total <= 0:
                continue
            checked_families += 1
            phys = bool(item.get("physical_grab", True))
            if not phys:
                fallback_families += 1
                continue
            static_cnt = int(item.get("static_batched", 0))
            pivot_off = float(item.get("max_pivot_offset_m", 0.0))
            proxy_ok = bool(item.get("proxy_supported", False))
            tested = bool(item.get("visual_hold_tested", False))
            passed = bool(item.get("visual_hold_passed", False))
            if (static_cnt > 0 or pivot_off > max_unproxied_pivot_m) and not proxy_ok:
                bad_families.append(
                    f"{fam}(static={static_cnt}, pivot={pivot_off:.2f}m, proxy_supported=False)"
                )
            elif not (tested and passed):
                bad_families.append(
                    f"{fam}(visual_hold_tested={tested}, visual_hold_passed={passed})"
                )
        if bad_families:
            add(
                "FAIL",
                "collectible_visual_hold",
                f"{len(bad_families)}/{checked_families} family failure(s): {'; '.join(bad_families[:4])}",
            )
        else:
            add(
                "PASS",
                "collectible_visual_hold",
                f"{checked_families} interactable family(s) verified ({fallback_families} intentional 1-click fallback(s))",
            )
    elif collectibles is None:
        add("INCONCLUSIVE", "collectible_visual_hold", "scene_audit.json missing 'collectibles' sweep section")
    else:
        add("SKIP", "collectible_visual_hold", "no collectible families declared in scene")

    # 2. Trigger-mechanism full coverage sweep (BUG-008 guard: every trigger class must be tested!)
    triggers = data.get("triggers")
    if isinstance(triggers, list) and triggers:
        untested_mechs: list[str] = []
        failed_mechs: list[str] = []
        covered = 0
        for trig in triggers:
            if not isinstance(trig, dict):
                continue
            mech = str(trig.get("mechanism", "unknown"))
            count = int(trig.get("count", 0))
            if count <= 0:
                continue
            reps = trig.get("representatives_tested", [])
            tested_n = len(reps) if isinstance(reps, list) else int(reps or 0)
            passed_n = int(trig.get("passed", 0))
            if tested_n < 1:
                untested_mechs.append(f"{mech}(count={count}, tested=0)")
            elif passed_n < 1:
                failed_mechs.append(f"{mech}(tested={tested_n}, passed=0)")
            else:
                covered += 1
        if untested_mechs or failed_mechs:
            parts = []
            if untested_mechs:
                parts.append(f"untested={', '.join(untested_mechs)}")
            if failed_mechs:
                parts.append(f"failed={', '.join(failed_mechs)}")
            add("FAIL", "trigger_mechanism_coverage", "; ".join(parts))
        else:
            add(
                "PASS",
                "trigger_mechanism_coverage",
                f"all {covered} trigger mechanism class(es) live-tested with passing representative(s)",
            )
    elif triggers is None:
        add("INCONCLUSIVE", "trigger_mechanism_coverage", "scene_audit.json missing 'triggers' mechanism sweep")
    else:
        add("SKIP", "trigger_mechanism_coverage", "no trigger mechanisms declared")

    # 3. Floating UI / dialogue text & scrim world-space depth/orientation (BUG-008 guard)
    floating_ui = data.get("floating_ui")
    if isinstance(floating_ui, dict):
        checked = int(floating_ui.get("checked", 0))
        occluded = int(floating_ui.get("occluded", 0))
        flipped = int(floating_ui.get("flipped", 0))
        min_behind = floating_ui.get("min_scrim_behind_m")
        if checked <= 0:
            add("SKIP", "floating_ui_scrim_depth", "0 floating text/UI elements declared")
        elif occluded > 0 or flipped > 0 or (min_behind is not None and float(min_behind) < 0.0):
            add(
                "FAIL",
                "floating_ui_scrim_depth",
                f"floating UI defect across {checked} checked: occluded={occluded}, flipped={flipped}, min_scrim_behind_m={min_behind}",
            )
        else:
            behind_s = f", min_scrim_behind={float(min_behind):.3f}m" if min_behind is not None else ""
            add(
                "PASS",
                "floating_ui_scrim_depth",
                f"{checked} floating text/UI element(s) upright, unmirrored, scrim strictly behind text{behind_s}",
            )
    else:
        add("SKIP", "floating_ui_scrim_depth", "no floating_ui audit section present")

    # 4. Left / Right hand symmetry matrix (BUG-007 guard)
    dual_actions = data.get("dual_hand_actions")
    if isinstance(dual_actions, list) and dual_actions:
        asym: list[str] = []
        for act in dual_actions:
            if not isinstance(act, dict):
                continue
            name = str(act.get("action", "unknown"))
            lt = bool(act.get("left_tested", False))
            lp = bool(act.get("left_passed", False))
            rt = bool(act.get("right_tested", False))
            rp = bool(act.get("right_passed", False))
            if not (lt and lp and rt and rp):
                asym.append(f"{name}(L={lt}/{lp}, R={rt}/{rp})")
        if asym:
            add(
                "FAIL",
                "dual_hand_symmetry",
                f"asymmetric or untested hand coverage: {'; '.join(asym)}",
            )
        else:
            add(
                "PASS",
                "dual_hand_symmetry",
                f"all {len(dual_actions)} dual-hand action(s) verified on BOTH left and right controllers",
            )
    elif dual_actions is None:
        add("INCONCLUSIVE", "dual_hand_symmetry", "scene_audit.json missing 'dual_hand_actions' symmetry matrix")
    else:
        add("SKIP", "dual_hand_symmetry", "no dual-hand actions declared")

    # 5. Body-zone vs world-interactable button conflict matrix (BUG-007 guard)
    conflicts = data.get("body_zone_conflicts")
    if isinstance(conflicts, list) and conflicts:
        bad_conf: list[str] = []
        for conf in conflicts:
            if not isinstance(conf, dict):
                continue
            zone = str(conf.get("zone", "unknown"))
            btn = str(conf.get("shared_button", "grip"))
            tested = bool(conf.get("overlap_tested", False))
            prio_ok = bool(conf.get("world_priority_passed", False))
            if not (tested and prio_ok):
                bad_conf.append(f"{zone}/{btn}(tested={tested}, world_priority={prio_ok})")
        if bad_conf:
            add(
                "FAIL",
                "body_zone_conflict_priority",
                f"body-zone overlap priority untested or failed: {'; '.join(bad_conf)}",
            )
        else:
            add(
                "PASS",
                "body_zone_conflict_priority",
                f"all {len(conflicts)} shared-button body-zone overlap(s) yield cleanly to focused world interactables",
            )
    else:
        add("SKIP", "body_zone_conflict_priority", "no shared-button body-zone conflicts declared")

    # 6. Mandatory visual capture checklist
    captures = data.get("visual_captures")
    if isinstance(captures, dict) and captures:
        missing_caps: list[str] = []
        uninspected: list[str] = []
        failed_caps: list[str] = []
        verified_cnt = 0
        na_cnt = 0
        for cat, entry in captures.items():
            if entry is None:
                missing_caps.append(cat)
                continue
            if isinstance(entry, str):
                if entry.strip().lower() == "n/a":
                    na_cnt += 1
                    continue
                p = _resolve_capture_path(entry, resolved.parent)
                if not p.is_file() or p.stat().st_size == 0:
                    missing_caps.append(f"{cat}({entry})")
                else:
                    verified_cnt += 1
            elif isinstance(entry, dict):
                if entry.get("na") is True or str(entry.get("path", "")).strip().lower() == "n/a":
                    na_cnt += 1
                    continue
                raw_p = str(entry.get("path", "")).strip()
                if not raw_p:
                    missing_caps.append(cat)
                    continue
                p = _resolve_capture_path(raw_p, resolved.parent)
                if not p.is_file() or p.stat().st_size == 0:
                    missing_caps.append(f"{cat}({raw_p})")
                    continue
                if str(entry.get("verdict", "PASS")).upper() == "FAIL":
                    failed_caps.append(cat)
                elif not bool(entry.get("inspected", False)):
                    uninspected.append(cat)
                else:
                    verified_cnt += 1
        if missing_caps or failed_caps or uninspected:
            detail_parts = []
            if missing_caps:
                detail_parts.append(f"missing={', '.join(missing_caps)}")
            if uninspected:
                detail_parts.append(f"uninspected={', '.join(uninspected)}")
            if failed_caps:
                detail_parts.append(f"failed={', '.join(failed_caps)}")
            add("FAIL", "visual_capture_checklist", "; ".join(detail_parts))
        else:
            add(
                "PASS",
                "visual_capture_checklist",
                f"{verified_cnt} key visual capture(s) present & inspected ({na_cnt} N/A)",
            )
    elif require_visual_captures:
        add("FAIL", "visual_capture_checklist", "--require-visual-captures set, but 'visual_captures' missing")
    else:
        add("SKIP", "visual_capture_checklist", "no visual_captures section declared")

    # 7. True 6-DOF weapon/hand decoupling & live HUD memory check (anti-fake-aiming guard)
    decoupling = data.get("weapon_decoupling")
    if isinstance(decoupling, dict):
        vm_follows = bool(decoupling.get("viewmodel_follows_hand", False))
        shot_follows = bool(decoupling.get("shot_follows_hand_ray", False))
        fake_stick = bool(decoupling.get("fake_stick_aim_used", False))
        hand_head_deg = float(decoupling.get("hand_head_angle_deg", 0.0))
        shot_dot = float(decoupling.get("shot_hand_dot", 0.0))
        cam_hijack_deg = float(decoupling.get("camera_hijack_deg", 999.0))
        hud_live = decoupling.get("hud_live_memory_bound")
        bad_parts: list[str] = []
        if fake_stick:
            bad_parts.append("fake_stick_aim_used=True (virtual right-stick/camera nudge is NOT 6-DOF hand aiming)")
        if not vm_follows:
            bad_parts.append("viewmodel_follows_hand=False (weapon still head/camera-locked)")
        if not shot_follows:
            bad_parts.append("shot_follows_hand_ray=False")
        if hand_head_deg < 25.0:
            bad_parts.append(f"hand_head_angle_deg={hand_head_deg:.1f}<25.0 (off-axis head/hand test too narrow)")
        if shot_dot < 0.95:
            bad_parts.append(f"shot_hand_dot={shot_dot:.3f}<0.950")
        if cam_hijack_deg > 2.0:
            bad_parts.append(f"camera_hijack_deg={cam_hijack_deg:.2f}>2.0 (firing yanked head camera)")
        if hud_live is False:
            bad_parts.append("hud_live_memory_bound=False (custom VR HUD vitals are hardcoded placeholders)")
        if bad_parts:
            add("FAIL", "weapon_6dof_decoupling", "; ".join(bad_parts))
        else:
            hud_s = ", hud_live_memory=True" if hud_live is True else ""
            add(
                "PASS",
                "weapon_6dof_decoupling",
                f"true 6-DOF viewmodel & shot ray verified (hand-head={hand_head_deg:.1f}deg, shot_dot={shot_dot:.3f}, cam_hijack={cam_hijack_deg:.2f}deg{hud_s})",
            )
    elif require_6dof_decoupling:
        add(
            "FAIL",
            "weapon_6dof_decoupling",
            "--require-6dof-decoupling set, but 'weapon_decoupling' section is missing",
        )
    else:
        add("SKIP", "weapon_6dof_decoupling", "no weapon_decoupling section declared")

    # 8. Optional E2E results JSON cross-check
    if e2e_path is not None:
        res_e2e = e2e_path.resolve()
        if not res_e2e.is_file():
            add("FAIL", "e2e_results", f"e2e_results.json not found: {res_e2e}")
        else:
            e2e = json.loads(res_e2e.read_text(encoding="utf-8-sig"))
            total = int(e2e.get("total", 0))
            passed = int(e2e.get("passed", 0))
            failed = int(e2e.get("failed", 0))
            if total > 0 and failed == 0 and passed == total:
                add("PASS", "e2e_results", f"{passed}/{total} E2E assertions passed (0 failed)")
            else:
                add("FAIL", "e2e_results", f"E2E incomplete or failing: passed={passed}, failed={failed}, total={total}")

    has_fail = any(c["status"] == "FAIL" for c in checks)
    has_inc = any(c["status"] == "INCONCLUSIVE" for c in checks)
    if has_fail:
        verdict, code = "FAIL", 1
    elif has_inc:
        verdict, code = "INCONCLUSIVE", 2
    else:
        verdict, code = "PASS", 0

    return {
        "audit_path": str(resolved),
        "verdict": verdict,
        "exit_code": code,
        "checks": checks,
    }


def format_scene_audit_report(report: dict[str, Any]) -> str:
    """Format a compact verdict-first scene-audit report."""
    lines = [f"verify-scene-audit: {report['audit_path']}"]
    for c in report["checks"]:
        lines.append(f"  {c['status']:<12} {c['name']:<30} {c['detail']}")
    lines.append(f"VERDICT {report['verdict']}")
    return "\n".join(lines)
