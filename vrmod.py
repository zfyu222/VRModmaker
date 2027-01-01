#!/usr/bin/env python3
"""VRModmaker pure-CLI workflow orchestrator (zero UI, zero voice)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from vrmod_lib.controls_check import evaluate_controls_log, format_controls_report
from vrmod_lib.gamma_check import evaluate_gamma_parity, format_gamma_report
from vrmod_lib.graphics_check import evaluate_bridge_log, format_graphics_report
from vrmod_lib.media import (
    build_media_from_plan,
    check_youtube_config,
    create_desktop_playtest_launcher,
    init_media_plan_template,
    probe_video,
    record_prerelease_session,
    remove_desktop_playtest_launcher,
    upload_youtube_video,
    watch_and_record_prerelease,
    youtube_auth_interactive,
)
from vrmod_lib.paths import DEFAULT_GAMES_DIR
from vrmod_lib.pe_detect import detect_game, format_detect_markdown
from vrmod_lib.playbook import format_lookup_text, lookup_playbook
from vrmod_lib.promo import (
    check_promo_config,
    post_to_discord,
    post_to_reddit,
    prepare_promo_bundle,
)
from vrmod_lib.release import (
    DEFAULT_TESTED_CONNECTION,
    DEFAULT_TESTED_GPU,
    DEFAULT_TESTED_HEADSET,
    audit_release,
    format_release_audit_report,
    init_release,
    pack_release,
    publish_release,
)
from vrmod_lib.runner import (
    HARNESS_TOOLS,
    run_doctor,
    run_under_xrsim,
    run_verify_stereo,
    run_verify_xr,
)
from vrmod_lib.scaffold import init_game, list_game_statuses
from vrmod_lib.scene_audit_check import evaluate_scene_audit, format_scene_audit_report
from vrmod_lib.toolbox import check_rea_doctor, format_toolbox_text, inspect_toolbox, run_rea


def _cmd_doctor(_args: argparse.Namespace) -> int:
    return run_doctor()


def _cmd_detect(args: argparse.Namespace) -> int:
    exe_override = Path(args.exe) if args.exe else None
    result = detect_game(Path(args.path), exe_override=exe_override)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"# Static Detection: {result['game_dir']}")
        print(format_detect_markdown(result))
    return 0


def _cmd_init(args: argparse.Namespace) -> int:
    game_dir = Path(args.game_dir) if args.game_dir else None
    exe = Path(args.exe) if args.exe else None
    games_root = Path(args.games_root) if args.games_root else DEFAULT_GAMES_DIR
    created = init_game(
        slug=args.slug,
        name=args.name,
        game_dir=game_dir,
        exe=exe,
        games_root=games_root,
        force=args.force,
    )
    print(f"Initialized game workspace: {created}")
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    games_root = Path(args.games_root) if args.games_root else DEFAULT_GAMES_DIR
    statuses = list_game_statuses(games_root=games_root, slug=args.slug)
    if not statuses:
        print(f"No game workspaces found under {games_root.resolve()}")
        return 0
    for s in statuses:
        print(
            f"[{s['slug']}] updated={s['updated']} | stage={s['stage']} | "
            f"engine={s['engine_info']} | route={s['route']} | "
            f"runtime={s['runtime']} | stereo={s['stereo']} | bugs={s['open_bugs']}"
        )
        print(f"  next: {s['next_action']}")
    return 0


def _cmd_lookup(args: argparse.Namespace) -> int:
    if not any(
        (args.design, args.principles, args.symptom, args.pattern, args.engine, args.api, args.guide, args.controls)
    ):
        sys.stderr.write(
            "ERROR: Provide at least one of --design, --principles, --controls, --symptom, --pattern, --engine, --api, or --guide.\n"
        )
        return 2
    res = lookup_playbook(
        design=args.design,
        principles=args.principles,
        symptom=args.symptom,
        pattern=args.pattern,
        engine=args.engine,
        api=args.api,
        guide=args.guide,
        controls=args.controls,
        limit=args.limit,
    )
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(format_lookup_text(res))
    return 0


def _cmd_verify_stereo(args: argparse.Namespace) -> int:
    extra = list(args.args)
    if extra and extra[0] == "--":
        extra = extra[1:]
    return run_verify_stereo(args.tool, extra)


def _cmd_verify_xr(args: argparse.Namespace) -> int:
    extra = list(args.extra)
    if extra and extra[0] == "--":
        extra = extra[1:]
    return run_verify_xr(Path(args.trace), expect_runtime=args.expect_runtime, extra_args=extra)


def _cmd_verify_graphics(args: argparse.Namespace) -> int:
    strict = bool(args.strict_real_runtime)
    report = evaluate_bridge_log(
        Path(args.log),
        require_api=args.require_api,
        require_debug_layer=args.require_debug_layer,
        require_concurrency_probe=args.require_concurrency_probe or strict,
        require_srgb_parity=args.require_srgb_parity or strict,
    )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_graphics_report(report))
    return int(report["exit_code"])


def _cmd_verify_controls(args: argparse.Namespace) -> int:
    report = evaluate_controls_log(
        Path(args.log),
        min_walk_dot=args.min_walk_dot,
        max_height_err=args.max_height_err,
        min_heading_spread_deg=args.min_heading_spread,
        require_turned_heading=not args.no_require_turned_heading,
        require_offcenter_turn=args.require_offcenter_turn,
        require_stationary_stability=args.require_stationary_stability,
        max_idle_pos_sway_m=args.max_idle_pos_sway,
        max_idle_rot_sway_deg=args.max_idle_rot_sway,
        handedness_swap_sticks=args.swap_sticks,
    )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_controls_report(report))
    return int(report["exit_code"])


def _cmd_verify_scene_audit(args: argparse.Namespace) -> int:
    e2e_path = Path(args.e2e) if args.e2e else None
    report = evaluate_scene_audit(
        Path(args.audit),
        e2e_path=e2e_path,
        max_unproxied_pivot_m=args.max_unproxied_pivot,
        require_visual_captures=args.require_visual_captures,
        require_6dof_decoupling=args.require_6dof_decoupling,
    )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_scene_audit_report(report))
    return int(report["exit_code"])


def _cmd_verify_gamma(args: argparse.Namespace) -> int:
    report = evaluate_gamma_parity(
        Path(args.vr_image),
        Path(args.ref_image),
        crop_fraction=args.crop,
        min_gamma_eff=args.min_gamma_eff,
        max_gamma_eff=args.max_gamma_eff,
        max_shadow_lift=args.max_shadow_lift,
    )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_gamma_report(report))
    return int(report["exit_code"])


def _cmd_run_xrsim(args: argparse.Namespace) -> int:
    app_args = list(args.app_args)
    if app_args and app_args[0] == "--":
        app_args = app_args[1:]
    out_dir = Path(args.out) if args.out else None
    return run_under_xrsim(
        exe=Path(args.exe),
        app_args=app_args,
        arch=args.arch,
        tape=args.tape,
        out_dir=out_dir,
        expect_runtime=args.expect_runtime,
        timeout_sec=args.timeout,
        max_frames=args.max_frames,
        capture_frames=args.capture_frames,
        run_check=not args.no_check,
    )


def _cmd_tools(args: argparse.Namespace) -> int:
    info = inspect_toolbox()
    rea_check: dict[str, object] | None = None
    rc = 0
    if args.check_rea:
        ok, summary = check_rea_doctor()
        rea_check = {"healthy": ok, "summary": summary}
        info["rea_doctor"] = rea_check
        if not ok:
            rc = 1
    if args.json:
        print(json.dumps(info, indent=2))
    else:
        print(format_toolbox_text(info))
        if rea_check is not None:
            tag = "[PASS]" if rea_check["healthy"] else "[FAIL]"
            print(f"\n{tag} REA Ghidra doctor: {rea_check['summary']}")
    return rc


def _cmd_rea(args: argparse.Namespace) -> int:
    rea_args = list(args.rea_args)
    if rea_args and rea_args[0] == "--":
        rea_args = rea_args[1:]
    return run_rea(rea_args)


def _resolve_release_dir(slug: str, games_root: str | None, release_dir: str | None) -> Path:
    if release_dir:
        return Path(release_dir)
    root = Path(games_root) if games_root else DEFAULT_GAMES_DIR
    return root / slug / "release"


def _cmd_release_init(args: argparse.Namespace) -> int:
    games_root = Path(args.games_root) if args.games_root else DEFAULT_GAMES_DIR
    rel_dir = Path(args.release_dir) if args.release_dir else None
    info = init_release(
        slug=args.slug,
        version=args.version,
        games_root=games_root,
        game_name=args.name,
        repo_name=args.repo_name,
        github_owner=args.owner,
        platform=args.platform,
        game_version=args.game_version,
        official_store_url=args.store_url,
        expected_exe=args.exe_name,
        expected_exe_sha256=args.exe_sha256,
        steam_folder_name=args.steam_folder,
        tested_gpu=args.tested_gpu,
        tested_headset=args.tested_headset,
        tested_connection=args.tested_connection,
        zh_patch_name=args.zh_patch_name,
        zh_patch_url=args.zh_patch_url,
        zh_patch_exe_sha256s=args.zh_patch_exe_sha256,
        auto_find_zh_patch=args.find_zh_patch,
        release_dir=rel_dir,
        force=args.force,
    )
    if args.json:
        print(json.dumps(info, indent=2, ensure_ascii=False))
    else:
        print(f"Initialized release staging: {info['release_dir']}")
        print(f"  GitHub repo name : {info['repo_name']} (v{info['mod_version']})")
        print(f"  Public repo tree : {info['repo_dir']}")
        print(f"  Player zip tree  : {info['package_dir']}")
        print(f"  Manual gate file : {info['permission_file']} (Status: PENDING)")
        cp = info.get("chinese_patch") or {}
        if cp.get("supported"):
            print(f"  Chinese patch    : {cp.get('name')} ({cp.get('url')})")
    return 0


def _cmd_release_audit(args: argparse.Namespace) -> int:
    rel_dir = _resolve_release_dir(args.slug, args.games_root, args.release_dir)
    report = audit_release(rel_dir, require_permission=args.require_permission)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(format_release_audit_report(report))
    return int(report["exit_code"])


def _cmd_release_pack(args: argparse.Namespace) -> int:
    rel_dir = _resolve_release_dir(args.slug, args.games_root, args.release_dir)
    out_dir = Path(args.out) if args.out else None
    res = pack_release(rel_dir, out_dir=out_dir, skip_audit=args.skip_audit)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"Packed player release archive: {res['zip_path']}")
        print(f"  SHA-256 : {res['sha256']} ({res['sha256_path']})")
        print(f"  Files   : {res['file_count']} ({res['size_bytes']} bytes)")
    return 0


def _cmd_release_publish(args: argparse.Namespace) -> int:
    rel_dir = _resolve_release_dir(args.slug, args.games_root, args.release_dir)
    res = publish_release(
        rel_dir,
        owner=args.owner,
        visibility=args.visibility,
        confirm_human_approved=args.confirm_human_approved,
        dry_run=args.dry_run,
    )
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif res.get("dry_run"):
        print(f"[DRY-RUN] Ready to publish {res['full_repo']} ({res['visibility']}) tag {res['tag']}:")
        for idx, step in enumerate(res["planned_steps"], start=1):
            print(f"  {idx}. {step}")
    else:
        print(f"Published {res['full_repo']} {res['tag']}!")
        print(f"  Repo URL    : {res['repo_url']}")
        print(f"  Release URL : {res['release_url']}")
    return 0


def _cmd_release_promo(args: argparse.Namespace) -> int:
    cfg_path = Path(args.config) if args.config else None
    if args.check_config:
        status = check_promo_config(cfg_path)
        if args.json:
            print(json.dumps(status, indent=2, ensure_ascii=False))
        else:
            r = status["reddit"]
            d = status["discord"]
            print(f"Promo config: {status['config_path']} ({'found' if status['config_exists'] else 'using env/defaults'})")
            print(f"  Reddit : {'READY' if r['ready'] else 'MISSING ' + ', '.join(r['missing'])} | user={r['username']} | subs={', '.join(r['subreddits'])}")
            print(f"  Discord: {'READY' if d['ready'] else 'MISSING ' + ', '.join(d['missing'])} | webhooks={d['webhook_count']} ({', '.join(d['webhooks_masked']) or 'none'})")
        return 0 if (status["reddit"]["ready"] or status["discord"]["ready"]) else 1

    if not args.slug:
        raise ValueError("Provide a game <slug> (or pass --check-config to inspect Reddit/Discord credentials).")

    rel_dir = _resolve_release_dir(args.slug, args.games_root, args.release_dir)
    subs = [s.strip() for s in args.subreddits.split(",") if s.strip()] if args.subreddits else None

    do_post_reddit = bool(args.post_reddit or args.post_all)
    do_post_discord = bool(args.post_discord or args.post_all)
    out: dict[str, object] = {}

    if args.prepare or (not do_post_reddit and not do_post_discord):
        prep = prepare_promo_bundle(
            rel_dir,
            owner=args.owner,
            subreddits=subs,
            config_path=cfg_path,
            force=not args.no_overwrite,
        )
        out["prepare"] = prep
        if not args.json:
            print(f"Prepared promo bundle: {prep['promo_dir']}")
            for wf in prep["written_files"]:
                print(f"  + {Path(wf).name}")

    rc = 0
    if do_post_reddit:
        r_res = post_to_reddit(
            rel_dir,
            confirm_human_approved=args.confirm_human_approved,
            dry_run=args.dry_run,
            subreddits_override=subs,
            config_path=cfg_path,
        )
        out["reddit"] = r_res
        if not r_res.get("dry_run") and not r_res.get("ok"):
            rc = 1
        if not args.json:
            if r_res.get("dry_run"):
                print(f"[DRY-RUN] Reddit ready={r_res['credentials_ready']} | subs={', '.join(r_res['subreddits'])} | title={r_res['title']}")
            else:
                for item in r_res["results"]:
                    tag = "OK" if item["ok"] else "FAIL"
                    print(f"  [Reddit r/{item['subreddit']}] {tag}: {item.get('url') or item.get('error')}")

    if do_post_discord:
        d_res = post_to_discord(
            rel_dir,
            confirm_human_approved=args.confirm_human_approved,
            dry_run=args.dry_run,
            config_path=cfg_path,
        )
        out["discord"] = d_res
        if not d_res.get("dry_run") and not d_res.get("ok"):
            rc = 1
        if not args.json:
            if d_res.get("dry_run"):
                print(f"[DRY-RUN] Discord ready={d_res['credentials_ready']} | webhooks={len(d_res['webhooks_masked'])} | embed={d_res['embed_title']}")
            else:
                for item in d_res["results"]:
                    tag = "OK" if item["ok"] else "FAIL"
                    print(f"  [Discord {item['webhook']}] {tag}: {item.get('message_id') or item.get('error')}")

    if args.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
    return rc


def _cmd_release_media(args: argparse.Namespace) -> int:
    cfg_path = Path(args.config) if args.config else None
    sec_path = Path(args.client_secret) if args.client_secret else None
    tok_path = Path(args.token_file) if args.token_file else None

    if args.check_config:
        st = check_youtube_config(client_secret_path=sec_path, token_path=tok_path, config_path=cfg_path)
        if args.json:
            print(json.dumps(st, indent=2, ensure_ascii=False))
        else:
            ff = st["ffmpeg"]
            print(f"ffmpeg : {ff['ffmpeg'] or 'MISSING (install: winget install Gyan.FFmpeg)'}")
            print(f"ffprobe: {ff['ffprobe'] or 'MISSING'}")
            print(f"YouTube: {'READY' if st['ready'] else 'MISSING ' + '; '.join(st['missing'])}")
        return 0 if (st["ffmpeg"]["ffmpeg"] and st["ready"]) else 1

    if args.youtube_auth:
        res = youtube_auth_interactive(client_secret_path=sec_path, token_path=tok_path, config_path=cfg_path)
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(f"YouTube OAuth saved: {res['token_path']} (scope: {res['scope']})")
        return 0

    if args.probe:
        info = probe_video(Path(args.probe))
        if args.json:
            print(json.dumps(info, indent=2, ensure_ascii=False))
        else:
            print(
                f"Video: {info['path']} | {info.get('width')}x{info.get('height')} @ {info.get('fps')}fps | "
                f"{info.get('duration_sec')}s | audio={info.get('has_audio')}"
            )
        return 0

    if not args.slug:
        raise ValueError("Provide a game <slug> (or use --check-config / --youtube-auth / --probe <video>).")
    rel_dir = _resolve_release_dir(args.slug, args.games_root, args.release_dir)

    if args.make_launcher:
        exe_p = Path(args.exe) if args.exe else None
        desk_p = Path(args.desktop_dir) if args.desktop_dir else None
        res = create_desktop_playtest_launcher(
            rel_dir,
            exe_path=exe_p,
            desktop_dir=desk_p,
            fps=args.fps,
            width=args.width,
            max_keep=args.max_keep,
            force=args.force,
        )
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif res.get("skipped"):
            print(f"[AUTO-OFF] Skipping Desktop launcher creation: {res['reason']}")
        else:
            print(f"Created Desktop playtest-record launcher: {res['launcher_path']}")
            print(f"  Game EXE : {res['exe_path']}")
            print(f"  Raw video: {res['raw_video_dir']}")
        return 0

    if args.remove_launcher:
        desk_p = Path(args.desktop_dir) if args.desktop_dir else None
        res = remove_desktop_playtest_launcher(rel_dir, desktop_dir=desk_p)
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif res["removed"]:
            print(f"Removed Desktop playtest-record launcher: {res['launcher_path']}")
        else:
            print(f"No Desktop playtest-record launcher found at: {res['launcher_path']}")
        return 0

    if args.watch_steam:
        exe_p = Path(args.exe) if args.exe else None
        res = watch_and_record_prerelease(
            rel_dir,
            exe_path=exe_p,
            process_name=args.process or "",
            window_title=args.window_title or "",
            fps=args.fps,
            width=args.width,
            max_keep=args.max_keep,
            once=args.once,
            force=args.force,
            dry_run=args.dry_run,
        )
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif res.get("skipped"):
            print(f"[AUTO-OFF] Skipping Steam watcher: {res['reason']}")
        elif res.get("dry_run"):
            print(
                f"[DRY-RUN] Pre-release Steam watcher ready: process={res['process_name']} "
                f"({res['encoder']}) -> {res['raw_video_dir']}"
            )
        else:
            print(
                f"Steam watcher stopped ({res.get('stopped_reason')}): "
                f"{len(res.get('recordings', []))} recording(s) saved."
            )
            for rec in res.get("recordings", []):
                print(f"  + {rec['output']} ({rec['duration_sec']}s, {rec['size_mb']} MB)")
        return 0

    if args.record_session:
        exe_p = Path(args.exe) if args.exe else None
        res = record_prerelease_session(
            rel_dir,
            exe_path=exe_p,
            window_title=args.window_title or "",
            fps=args.fps,
            width=args.width,
            max_keep=args.max_keep,
            force=args.force,
            dry_run=args.dry_run,
        )
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif res.get("skipped"):
            print(f"[AUTO-OFF] Skipping recording: {res['reason']}")
        elif res.get("dry_run"):
            print(f"[DRY-RUN] Pre-release auto-record ready ({res['encoder']}) -> {res['output']}")
        else:
            print(f"Recorded pre-release playtest ({res['duration_sec']}s, {res['size_mb']} MB): {res['output']}")
        return 0

    if args.init_plan:
        vid_p = Path(args.video) if args.video else None
        plan_p = init_media_plan_template(rel_dir, source_video=vid_p, force=args.force)
        if args.json:
            print(json.dumps({"plan_path": str(plan_p)}, indent=2, ensure_ascii=False))
        else:
            print(f"Media plan created: {plan_p}")
        return 0

    if args.build:
        plan_p = Path(args.plan) if args.plan else None
        res = build_media_from_plan(rel_dir, plan_path=plan_p, owner=args.owner)
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(f"Built release media in {res['media_dir']}:")
            for g in res["gifs"]:
                print(f"  + GIF: {g['name']} ({g['size_mb']} MB, {g['width']}px @ {g['fps']}fps)")
            if res["trailer"]:
                print(f"  + Trailer: {res['trailer']['output']} ({res['trailer']['duration_sec']}s, {res['trailer']['size_mb']} MB)")
            if res["full_video"]:
                print(f"  + Full MP4: {res['full_video']['output']} ({res['full_video']['duration_sec']}s, {res['full_video']['size_mb']} MB)")
            if res["thumbnail"]:
                print(f"  + Thumbnail: {res['thumbnail']['output']}")
            print(f"  + YouTube metadata: {res['youtube_metadata']}")
        return 0

    if args.upload_youtube:
        res = upload_youtube_video(
            rel_dir,
            video_path=Path(args.video) if args.video else None,
            metadata_path=Path(args.metadata) if args.metadata else None,
            thumbnail_path=Path(args.thumbnail) if args.thumbnail else None,
            privacy=args.privacy,
            client_secret_path=sec_path,
            token_path=tok_path,
            config_path=cfg_path,
            confirm_human_approved=args.confirm_human_approved,
            dry_run=args.dry_run,
        )
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif res.get("dry_run"):
            print(
                f"[DRY-RUN] YouTube ready={res['ready']} | privacy={res['privacy']} | "
                f"size={res['size_mb']} MB | title={res['title']}"
            )
        else:
            print(f"Uploaded to YouTube ({res['privacy']}): {res['url']} (thumbnail={res['thumbnail_uploaded']})")
        return 0

    raise ValueError("Specify an action: --check-config, --probe, --make-launcher, --remove-launcher, --record-session, --watch-steam, --init-plan, --build, --youtube-auth, or --upload-youtube.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vrmod.py",
        description="Game-agnostic, zero-UI, zero-voice AI VR modding workflow CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor", help="Check environment, vendor repos, skills, and native builds.")
    p_doc.set_defaults(func=_cmd_doctor)

    p_det = sub.add_parser("detect", help="Detect PE arch, SHA-256, engine, API, anti-cheat, and route.")
    p_det.add_argument("path", help="Game directory or executable path.")
    p_det.add_argument("--exe", help="Explicit primary executable override.")
    p_det.add_argument("--json", action="store_true", help="Print JSON output.")
    p_det.set_defaults(func=_cmd_detect)

    p_init = sub.add_parser("init", help="Scaffold a per-game workspace under games/<slug>/.")
    p_init.add_argument("slug", help="Lowercase slug (e.g. my-game).")
    p_init.add_argument("--name", required=True, help="Human-readable game name.")
    p_init.add_argument("--game-dir", help="Optional game directory for automatic detection.")
    p_init.add_argument("--exe", help="Optional executable path for automatic detection.")
    p_init.add_argument("--games-root", help="Override games root directory.")
    p_init.add_argument("--force", action="store_true", help="Overwrite template docs if present.")
    p_init.set_defaults(func=_cmd_init)

    p_stat = sub.add_parser("status", help="Show compact status summary for initialized games.")
    p_stat.add_argument("slug", nargs="?", help="Optional single game slug.")
    p_stat.add_argument("--games-root", help="Override games root directory.")
    p_stat.set_defaults(func=_cmd_status)

    p_lk = sub.add_parser(
        "lookup",
        help="Compact English-only targeted lookup across VR design benchmarks/first principles, controls docs, playbook, and vrframework guides.",
    )
    p_lk.add_argument(
        "--design",
        help="Search .agents/skills/vr-game-design/benchmarks/ (DESIGN-### & FP-##) using English-only keywords/phrases (translate non-English concepts to English first).",
    )
    p_lk.add_argument(
        "--principles",
        action="store_true",
        help="Print all Tier-0 always-read VR Design First Principles (FP-01..FP-09, open-evolving).",
    )
    p_lk.add_argument("--symptom", help="Search playbook failure-atlas.md and symptom-index.md.")
    p_lk.add_argument("--pattern", help="Search playbook pattern-catalog.md by ID or keyword.")
    p_lk.add_argument("--engine", help="Query playbook prior_art.py by engine.")
    p_lk.add_argument("--api", help="Query playbook prior_art.py by graphics API.")
    p_lk.add_argument("--guide", help="Search vendor/vrframework/guides/ for engine-hooking architecture.")
    p_lk.add_argument("--controls", help="Search .agents/skills/vr-controls-design/ for interaction and comfort patterns.")
    p_lk.add_argument("--limit", type=int, default=15, help="Max matches per section (default 15).")
    p_lk.add_argument("--json", action="store_true", help="Print JSON output.")
    p_lk.set_defaults(func=_cmd_lookup)

    p_st = sub.add_parser("verify-stereo", help="Run a vr-mod-test-harness script and forward verdict exit code.")
    p_st.add_argument("tool", choices=HARNESS_TOOLS, help="Harness script name.")
    p_st.add_argument("args", nargs=argparse.REMAINDER, help="Arguments passed verbatim to the harness script.")
    p_st.set_defaults(func=_cmd_verify_stereo)

    p_xr = sub.add_parser("verify-xr", help="Validate an xr-tape .ndjson trace via xrtape_check.py.")
    p_xr.add_argument("trace", help="Path to .ndjson trace file.")
    p_xr.add_argument("--expect-runtime", help="Expected OpenXR runtime name (e.g. xr-sim).")
    p_xr.add_argument("extra", nargs=argparse.REMAINDER, help="Extra arguments passed to xrtape_check.py.")
    p_xr.set_defaults(func=_cmd_verify_xr)

    p_gfx = sub.add_parser(
        "verify-graphics",
        help="Verify real-runtime D3D11/OpenXR device & thread-safety contracts from a bridge log.",
    )
    p_gfx.add_argument("log", help="Path to native OpenXR bridge log (e.g. xr_bridge.log).")
    p_gfx.add_argument(
        "--require-api",
        choices=("auto", "d3d11", "d3d12", "vulkan"),
        default="auto",
        help="Graphics API contract to enforce (default: auto).",
    )
    p_gfx.add_argument(
        "--require-debug-layer",
        action="store_true",
        help="Require D3D11 Debug Layer activation with 0 ERROR/CORRUPTION messages.",
    )
    p_gfx.add_argument(
        "--require-concurrency-probe",
        action="store_true",
        help="Require test-mode OpenXR concurrency probe activation and clean pass.",
    )
    p_gfx.add_argument(
        "--require-srgb-parity",
        action="store_true",
        help="Require logged Blitter SRV/RTV format pairing proving sRGB parity (catches TYPELESS double-gamma).",
    )
    p_gfx.add_argument(
        "--strict-real-runtime",
        action="store_true",
        help="Shortcut enabling --require-srgb-parity and --require-concurrency-probe for final QA gates.",
    )
    p_gfx.add_argument("--json", action="store_true", help="Print JSON output.")
    p_gfx.set_defaults(func=_cmd_verify_graphics)

    p_ctl = sub.add_parser(
        "verify-controls",
        help="Verify multi-heading walk vector alignment, standing eye-height baseline, and turning from controls.jsonl.",
    )
    p_ctl.add_argument("log", help="Path to controls.jsonl.")
    p_ctl.add_argument("--min-walk-dot", type=float, default=0.90, help="Min cosine alignment between displacement and expected walk dir (default 0.90).")
    p_ctl.add_argument("--max-height-err", type=float, default=0.15, help="Max |cam_y - orig_cam_y| standing eye-height error in meters (default 0.15).")
    p_ctl.add_argument("--min-heading-spread", type=float, default=45.0, help="Min heading spread (deg) across walk samples (default 45).")
    p_ctl.add_argument("--no-require-turned-heading", action="store_true", help="Do not fail if walking was only tested at one heading.")
    p_ctl.add_argument("--require-offcenter-turn", action="store_true", help="Fail if stationary turns were only tested near roomscale origin (hmd_xz < 0.15m).")
    p_ctl.add_argument("--require-stationary-stability", action="store_true", help="Fail unless >=5-tick stationary 3D idle window proves zero CameraShake/breathing sway.")
    p_ctl.add_argument("--max-idle-pos-sway", type=float, default=0.005, help="Max stationary 3D camera XYZ sway in meters (default 0.005 = 0.5cm).")
    p_ctl.add_argument("--max-idle-rot-sway", type=float, default=0.25, help="Max stationary 3D camera pitch/yaw/roll sway in degrees (default 0.25).")
    p_ctl.add_argument("--swap-sticks", action="store_true", help="Treat stick_r as movement and stick_l as turn.")
    p_ctl.add_argument("--json", action="store_true", help="Print JSON output.")
    p_ctl.set_defaults(func=_cmd_verify_controls)

    p_sa = sub.add_parser(
        "verify-scene-audit",
        help="Verify full-scene asset sweep, trigger-mechanism coverage, hand symmetry, body-zone priority, and visual captures.",
    )
    p_sa.add_argument("audit", help="Path to scene_audit.json produced by QA.")
    p_sa.add_argument("--e2e", help="Optional path to e2e_results.json to verify 0 failed E2E assertions.")
    p_sa.add_argument("--max-unproxied-pivot", type=float, default=0.25, help="Max pivot offset (m) allowed without a visual proxy (default 0.25).")
    p_sa.add_argument("--require-visual-captures", action="store_true", help="Fail if 'visual_captures' checklist is missing.")
    p_sa.add_argument(
        "--require-6dof-decoupling",
        action="store_true",
        help="Fail unless true 6-DOF hand-held weapon transform & decoupled hand-ray firing (zero fake stick-aim / camera yank) are proven.",
    )
    p_sa.add_argument("--json", action="store_true", help="Print JSON output.")
    p_sa.set_defaults(func=_cmd_verify_scene_audit)

    p_gam = sub.add_parser(
        "verify-gamma",
        help="Verify VR eye image vs flat-screen reference luminance/gamma parity (catches double-gamma dark banding).",
    )
    p_gam.add_argument("vr_image", help="Path to VR eye capture PNG/JPG.")
    p_gam.add_argument("ref_image", help="Path to matched flat-screen/desktop reference PNG/JPG.")
    p_gam.add_argument("--crop", type=float, default=0.70, help="Central FOV crop fraction (default 0.70).")
    p_gam.add_argument("--min-gamma-eff", type=float, default=0.72, help="Min effective gamma before failing double-gamma (default 0.72).")
    p_gam.add_argument("--max-gamma-eff", type=float, default=1.45, help="Max effective gamma before failing crushed blacks (default 1.45).")
    p_gam.add_argument("--max-shadow-lift", type=float, default=1.90, help="Max p15 dark shadow lift ratio vs reference (default 1.90).")
    p_gam.add_argument("--json", action="store_true", help="Print JSON output.")
    p_gam.set_defaults(func=_cmd_verify_gamma)

    p_run = sub.add_parser("run-xrsim", help="Run an OpenXR executable under process-scoped xr-sim (and optional xr-tape).")
    p_run.add_argument("--exe", required=True, help="Target OpenXR executable path.")
    p_run.add_argument("--arch", choices=("auto", "x64", "x86"), default="auto", help="Target architecture.")
    p_run.add_argument("--tape", action="store_true", help="Attach xr-tape API layer with silent-failure guards.")
    p_run.add_argument("--out", help="Output root directory for xrsim/ and xrtape/ artifacts.")
    p_run.add_argument("--timeout", type=int, default=180, help="Timeout in seconds (default 180).")
    p_run.add_argument("--max-frames", type=int, default=0, help="Optional XRTAPE_MAX_FRAMES.")
    p_run.add_argument("--capture-frames", type=int, default=0, help="Optional XRTAPE_CAPTURE_FRAMES.")
    p_run.add_argument("--no-check", action="store_true", help="Skip automatic xrtape_check.py run.")
    p_run.add_argument("--expect-runtime", default="xr-sim", help="Expected runtime for xrtape_check.py.")
    p_run.add_argument("app_args", nargs=argparse.REMAINDER, help="Optional args after '--' forwarded to the exe.")
    p_run.set_defaults(func=_cmd_run_xrsim)

    p_tools = sub.add_parser("tools", help="List configured external RE tools (from tools.json).")
    p_tools.add_argument("--json", action="store_true", help="Print JSON output.")
    p_tools.add_argument("--check-rea", action="store_true", help="Also run REA Ghidra health check.")
    p_tools.set_defaults(func=_cmd_tools)

    p_rea = sub.add_parser("rea", help="Run REA + Ghidra CLI with Windows NTFS path guards.")
    p_rea.add_argument("rea_args", nargs=argparse.REMAINDER, help="Arguments forwarded to REA CLI.")
    p_rea.set_defaults(func=_cmd_rea)

    p_ri = sub.add_parser(
        "release-init",
        help="Scaffold manual-gate GitHub release staging (bilingual READMEs, one-click installer/uninstaller, bilingual manuals).",
    )
    p_ri.add_argument("slug", help="Game workspace slug (under games/<slug>/).")
    p_ri.add_argument("--version", required=True, help="Release semantic version (e.g. 1.0.0).")
    p_ri.add_argument("--name", help="Human-readable English game name (auto-read from TARGET_PROFILE.md if omitted).")
    p_ri.add_argument("--repo-name", help="Override GitHub repo name (must end with '-vrmod').")
    p_ri.add_argument("--owner", default="<your-github-username>", help="GitHub username or org.")
    p_ri.add_argument("--platform", default="Steam (PC)", help="Supported store platform (default: Steam (PC)).")
    p_ri.add_argument("--game-version", default="TBD (record tested game build/version)", help="Supported game version/build string.")
    p_ri.add_argument("--store-url", default="https://store.steampowered.com/", help="Official game store URL.")
    p_ri.add_argument("--exe-name", help="Primary game executable filename (auto-read from TARGET_PROFILE.md if omitted).")
    p_ri.add_argument("--exe-sha256", help="Pinned vanilla game executable SHA-256.")
    p_ri.add_argument("--steam-folder", help="Steam steamapps/common folder name for installer auto-detection.")
    p_ri.add_argument("--tested-gpu", default=DEFAULT_TESTED_GPU, help="Tested GPU label.")
    p_ri.add_argument("--tested-headset", default=DEFAULT_TESTED_HEADSET, help="Tested VR headset label.")
    p_ri.add_argument("--tested-connection", default=DEFAULT_TESTED_CONNECTION, help="Tested PCVR streaming/runtime label.")
    p_ri.add_argument("--zh-patch-name", help="Compatible Chinese localization patch name (if game lacks official Chinese).")
    p_ri.add_argument("--zh-patch-url", help="Download URL for compatible Chinese patch (prefer author's GitHub repo URL).")
    p_ri.add_argument(
        "--zh-patch-exe-sha256",
        action="append",
        help="Optional extra EXE SHA-256 accepted by installer when a Chinese patch modifies the EXE (repeatable).",
    )
    p_ri.add_argument(
        "--find-zh-patch",
        action="store_true",
        help="Auto-search the GitHub owner's repositories via 'gh' CLI for a matching Chinese localization patch repo.",
    )
    p_ri.add_argument("--games-root", help="Override games root directory.")
    p_ri.add_argument("--release-dir", help="Override release staging output directory.")
    p_ri.add_argument("--force", action="store_true", help="Overwrite existing release staging files.")
    p_ri.add_argument("--json", action="store_true", help="Print JSON output.")
    p_ri.set_defaults(func=_cmd_release_init)

    p_ra = sub.add_parser(
        "release-audit",
        help="Audit release staging: <name>-vrmod naming, EN+ZH README purity, screenshots, one-click zip scripts, and zero leaks.",
    )
    p_ra.add_argument("slug", help="Game workspace slug.")
    p_ra.add_argument("--games-root", help="Override games root directory.")
    p_ra.add_argument("--release-dir", help="Override release staging directory.")
    p_ra.add_argument(
        "--require-permission",
        action="store_true",
        help="Fail closed if RELEASE_PERMISSION.md is not APPROVED by the human.",
    )
    p_ra.add_argument("--json", action="store_true", help="Print JSON output.")
    p_ra.set_defaults(func=_cmd_release_audit)

    p_rp = sub.add_parser(
        "release-pack",
        help="Audit and build the player-ready <english-name>-vrmod-v<version>.zip + .sha256 archive.",
    )
    p_rp.add_argument("slug", help="Game workspace slug.")
    p_rp.add_argument("--games-root", help="Override games root directory.")
    p_rp.add_argument("--release-dir", help="Override release staging directory.")
    p_rp.add_argument("--out", help="Override output dist directory.")
    p_rp.add_argument("--skip-audit", action="store_true", help="Skip pre-pack audit (not recommended).")
    p_rp.add_argument("--json", action="store_true", help="Print JSON output.")
    p_rp.set_defaults(func=_cmd_release_pack)

    p_rpub = sub.add_parser(
        "release-publish",
        help="MANUAL-GATE ONLY: publish audited <english-name>-vrmod repo and tested zip release to GitHub via gh CLI.",
    )
    p_rpub.add_argument("slug", help="Game workspace slug.")
    p_rpub.add_argument("--owner", help="GitHub username or org (defaults to RELEASE_PERMISSION.md or gh auth user).")
    p_rpub.add_argument("--visibility", choices=("public", "private"), help="GitHub repo visibility (default from RELEASE_PERMISSION.md).")
    p_rpub.add_argument("--games-root", help="Override games root directory.")
    p_rpub.add_argument("--release-dir", help="Override release staging directory.")
    p_rpub.add_argument(
        "--confirm-human-approved",
        action="store_true",
        help="Required confirmation flag: ONLY pass after the human explicitly confirms the mod is ready to publish.",
    )
    p_rpub.add_argument("--dry-run", action="store_true", help="Validate gates and print planned GitHub publish steps without pushing.")
    p_rpub.add_argument("--json", action="store_true", help="Print JSON output.")
    p_rpub.set_defaults(func=_cmd_release_publish)

    p_rpro = sub.add_parser(
        "release-promo",
        help="Generate Reddit/Discord/Steam/Bilibili promo assets and (with manual gate) post via official Reddit OAuth2 & Discord Webhooks.",
    )
    p_rpro.add_argument("slug", nargs="?", help="Game workspace slug (optional when using --check-config).")
    p_rpro.add_argument("--check-config", action="store_true", help="Check Reddit & Discord credential/config readiness (secret-safe).")
    p_rpro.add_argument("--prepare", action="store_true", help="Generate/refresh release/promo/ files without posting.")
    p_rpro.add_argument("--post-reddit", action="store_true", help="MANUAL-GATE: submit self-post to configured subreddits via Reddit OAuth2 API.")
    p_rpro.add_argument("--post-discord", action="store_true", help="MANUAL-GATE: post rich embed to configured Discord Webhook URL(s).")
    p_rpro.add_argument("--post-all", action="store_true", help="MANUAL-GATE: post to both Reddit and Discord.")
    p_rpro.add_argument("--subreddits", help="Comma-separated subreddit override (e.g. flat2vr,pcvr,virtualreality).")
    p_rpro.add_argument("--owner", help="Optional GitHub owner override for promo links.")
    p_rpro.add_argument("--config", help="Optional path to publish.local.json override.")
    p_rpro.add_argument("--games-root", help="Override games root directory.")
    p_rpro.add_argument("--release-dir", help="Override release staging directory.")
    p_rpro.add_argument("--no-overwrite", action="store_true", help="Keep manually edited promo files instead of overwriting.")
    p_rpro.add_argument(
        "--confirm-human-approved",
        action="store_true",
        help="Required confirmation flag for --post-reddit / --post-discord / --post-all.",
    )
    p_rpro.add_argument("--dry-run", action="store_true", help="Preview Reddit/Discord targets and readiness without sending HTTP requests.")
    p_rpro.add_argument("--json", action="store_true", help="Print JSON output.")
    p_rpro.set_defaults(func=_cmd_release_promo)

    p_rmed = sub.add_parser(
        "release-media",
        help="PC pre-release auto-recording, highlight clipping, GitHub GIF generation, and manual-gate YouTube Data API v3 upload.",
    )
    p_rmed.add_argument("slug", nargs="?", help="Game workspace slug.")
    p_rmed.add_argument("--check-config", action="store_true", help="Check ffmpeg/ffprobe and YouTube OAuth readiness.")
    p_rmed.add_argument("--probe", help="Inspect a local MP4/MKV video file with ffprobe.")
    p_rmed.add_argument(
        "--make-launcher",
        action="store_true",
        help="Create a one-click Desktop .bat launcher (Playtest_<slug>_VR_Record.bat) for pre-release playtest + auto-recording.",
    )
    p_rmed.add_argument(
        "--remove-launcher",
        action="store_true",
        help="Remove the pre-release Desktop playtest-record .bat launcher (also called automatically by release-publish).",
    )
    p_rmed.add_argument("--desktop-dir", help="Optional Desktop directory override for --make-launcher / --remove-launcher.")
    p_rmed.add_argument(
        "--watch-steam",
        action="store_true",
        help="Background pre-release watcher: auto-records whenever the player launches the game from Steam, stops on game exit, and auto-exits once APPROVED.",
    )
    p_rmed.add_argument("--process", help="Target game process name for --watch-steam (auto-inferred from TARGET_PROFILE.md / manifest.json if omitted).")
    p_rmed.add_argument("--once", action="store_true", help="Exit --watch-steam after recording one full playtest session.")
    p_rmed.add_argument("--record-session", action="store_true", help="Record PC gameplay pre-release (auto-disabled once RELEASE_PERMISSION.md is APPROVED).")
    p_rmed.add_argument("--exe", help="Game executable path to launch during --record-session.")
    p_rmed.add_argument("--window-title", help="Optional window title to capture instead of full desktop.")
    p_rmed.add_argument("--fps", type=int, default=60, help="Recording FPS for --record-session (default 60).")
    p_rmed.add_argument("--width", type=int, default=1920, help="Max recording width for --record-session (default 1920).")
    p_rmed.add_argument("--max-keep", type=int, default=3, help="Max raw pre-release recordings to keep (default 3).")
    p_rmed.add_argument("--init-plan", action="store_true", help="Create starter release/media/media_plan.json.")
    p_rmed.add_argument("--video", help="Source or upload video MP4 path.")
    p_rmed.add_argument("--plan", help="Path to custom media_plan.json.")
    p_rmed.add_argument("--build", action="store_true", help="Build GitHub GIFs, highlight trailer, full MP4, thumbnail & YouTube metadata from media_plan.json.")
    p_rmed.add_argument("--youtube-auth", action="store_true", help="Run one-time local browser OAuth 2.0 flow for YouTube upload.")
    p_rmed.add_argument("--upload-youtube", action="store_true", help="MANUAL-GATE: upload video + thumbnail via YouTube Data API v3.")
    p_rmed.add_argument("--metadata", help="Override youtube_metadata.json path.")
    p_rmed.add_argument("--thumbnail", help="Override thumbnail image path.")
    p_rmed.add_argument("--privacy", choices=("public", "unlisted", "private"), help="Override YouTube privacyStatus.")
    p_rmed.add_argument("--owner", help="Optional GitHub owner override for metadata links.")
    p_rmed.add_argument("--client-secret", help="Path to Google OAuth youtube_client_secret.json.")
    p_rmed.add_argument("--token-file", help="Path to youtube_token.json.")
    p_rmed.add_argument("--config", help="Optional publish.local.json override.")
    p_rmed.add_argument("--games-root", help="Override games root directory.")
    p_rmed.add_argument("--release-dir", help="Override release staging directory.")
    p_rmed.add_argument("--force", action="store_true", help="Overwrite existing media_plan.json or override post-release auto-record off.")
    p_rmed.add_argument("--confirm-human-approved", action="store_true", help="Required confirmation flag for --upload-youtube.")
    p_rmed.add_argument("--dry-run", action="store_true", help="Preview --record-session or --upload-youtube without executing live actions.")
    p_rmed.add_argument("--json", action="store_true", help="Print JSON output.")
    p_rmed.set_defaults(func=_cmd_release_media)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (FileNotFoundError, FileExistsError, ValueError, RuntimeError) as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())
