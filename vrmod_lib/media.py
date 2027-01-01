"""PC gameplay video processing (GIFs, highlight clips, thumbnails) & manual-gate YouTube Data API v3 uploader.

Uses Python standard library ONLY + optional external `ffmpeg` / `ffprobe` binaries.
Supports:
  - Probing PC gameplay recordings (`OBS`, `NVIDIA App / ShadowPlay`, etc.).
  - High-quality 2-pass palette-optimized GIFs (`palettegen` + `paletteuse`) sized for GitHub READMEs (<= 10 MB limit).
  - Cutting & concatenating 30-60s highlight trailers and trimmed 5-10 min full gameplay MP4s + thumbnails.
  - Generating YouTube Chapters / metadata JSON and Bilibili video copy from a `media_plan.json`.
  - Official YouTube Data API v3 OAuth 2.0 loopback auth + resumable `videos.insert` + `thumbnails.set`
    under the same strict manual gate (`RELEASE_PERMISSION.md == APPROVED` + `--confirm-human-approved`).
"""

from __future__ import annotations

import datetime as _dt
import http.server
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, Callable

from .paths import REPO_ROOT
from .promo import DEFAULT_PROMO_CONFIG_PATH, _read_permission_meta, _require_human_approval

YOUTUBE_UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
YOUTUBE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
YOUTUBE_TOKEN_URL = "https://oauth2.googleapis.com/token"
YOUTUBE_RESUMABLE_UPLOAD_URL = (
    "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
)
YOUTUBE_THUMBNAIL_URL_TMPL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}"

DEFAULT_YOUTUBE_CLIENT_SECRET = REPO_ROOT / "youtube_client_secret.json"
DEFAULT_YOUTUBE_TOKEN = REPO_ROOT / "youtube_token.json"
GITHUB_GIF_HARD_LIMIT_BYTES = 10 * 1024 * 1024  # 10 MB GitHub README image limit
GITHUB_GIF_TARGET_BYTES = 6 * 1024 * 1024       # 6 MB comfortable fast-loading target


HttpRequestFn = Callable[[str, str, bytes, dict[str, str], float], tuple[int, dict[str, str], str]]


def _default_http_request(
    method: str,
    url: str,
    body: bytes,
    headers: dict[str, str],
    timeout: float = 60.0,
) -> tuple[int, dict[str, str], str]:
    req = urllib.request.Request(url, data=body if method != "GET" else None, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            return int(resp.status), resp_headers, raw
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
        resp_headers = {k.lower(): v for k, v in exc.headers.items()} if exc.headers else {}
        return int(exc.code), resp_headers, err_body


def find_ffmpeg() -> dict[str, str | None]:
    """Locate ffmpeg and ffprobe executables on PATH or common Windows install locations."""
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")

    if not ffmpeg:
        local_app = Path(os.environ.get("LOCALAPPDATA", ""))
        candidates = [
            local_app / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe",
            Path("C:/ffmpeg/bin/ffmpeg.exe"),
            Path("C:/Program Files/ffmpeg/bin/ffmpeg.exe"),
            Path("D:/StaticHanHua/Tools/ffmpeg/bin/ffmpeg.exe"),
        ]
        winget_pkgs = local_app / "Microsoft" / "WinGet" / "Packages"
        if winget_pkgs.is_dir():
            candidates.extend(sorted(winget_pkgs.glob("Gyan.FFmpeg*/**/bin/ffmpeg.exe")))
        for cand in candidates:
            if cand.is_file():
                ffmpeg = str(cand)
                probe_sibling = cand.with_name("ffprobe.exe")
                if not ffprobe and probe_sibling.is_file():
                    ffprobe = str(probe_sibling)
                break

    if ffmpeg and not ffprobe:
        probe_sibling = Path(ffmpeg).with_name("ffprobe.exe" if os.name == "nt" else "ffprobe")
        if probe_sibling.is_file():
            ffprobe = str(probe_sibling)

    return {"ffmpeg": ffmpeg, "ffprobe": ffprobe}


def should_prerelease_record(release_dir: Path) -> tuple[bool, str]:
    """Return (should_record, reason). Enabled automatically pre-release; OFF once APPROVED/released."""
    status, _ = _read_permission_meta(release_dir.resolve())
    if status == "APPROVED":
        return False, "RELEASE_PERMISSION.md is APPROVED (post-release auto-recording disabled)"
    return True, f"pre-release state (RELEASE_PERMISSION={status}); auto-recording enabled"


def _ffmpeg_supports_encoder(ffmpeg_bin: str, encoder: str) -> bool:
    try:
        cp = subprocess.run(
            [ffmpeg_bin, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return cp.returncode == 0 and encoder in (cp.stdout or "")
    except Exception:
        return False


def prune_raw_recordings(raw_dir: Path, max_keep: int = 3) -> list[str]:
    """Keep only the newest `max_keep` pre-release MP4 recordings to prevent disk bloat."""
    if not raw_dir.is_dir() or max_keep <= 0:
        return []
    mp4s = sorted(
        (p for p in raw_dir.iterdir() if p.is_file() and p.suffix.lower() in {".mp4", ".mkv", ".mov"}),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    removed: list[str] = []
    for old in mp4s[max_keep:]:
        try:
            old.unlink()
            removed.append(str(old))
        except OSError:
            pass
    return removed


def record_prerelease_session(
    release_dir: Path,
    *,
    exe_path: Path | None = None,
    window_title: str = "",
    fps: int = 60,
    width: int = 1920,
    max_keep: int = 3,
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Pre-release PC auto-recorder: records desktop/game window while the game runs, auto-disabled after release."""
    rel = release_dir.resolve()
    allowed, reason = should_prerelease_record(rel)
    if not allowed and not force:
        return {
            "recorded": False,
            "skipped": True,
            "reason": reason,
            "output": "",
        }

    raw_dir = rel / "raw_video"
    raw_dir.mkdir(parents=True, exist_ok=True)
    slug = rel.parent.name
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_mp4 = raw_dir / f"{slug}_playtest_{stamp}.mp4"

    found = find_ffmpeg()
    ffmpeg_bin = found["ffmpeg"] or "ffmpeg"
    use_nvenc = bool(found["ffmpeg"] and _ffmpeg_supports_encoder(ffmpeg_bin, "h264_nvenc"))
    vcodec_args = (
        ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20"]
        if use_nvenc
        else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]
    )
    grab_input = f"title={window_title}" if window_title else "desktop"
    ffmpeg_cmd = [
        ffmpeg_bin,
        "-y",
        "-f",
        "gdigrab",
        "-framerate",
        str(fps),
        "-draw_mouse",
        "0",
        "-i",
        grab_input,
        "-vf",
        f"scale='min({width},iw)':-2",
        *vcodec_args,
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]

    if dry_run:
        return {
            "recorded": False,
            "skipped": False,
            "dry_run": True,
            "reason": reason,
            "ffmpeg_found": bool(found["ffmpeg"]),
            "encoder": "h264_nvenc" if use_nvenc else "libx264",
            "output": str(out_mp4),
            "command": ffmpeg_cmd,
        }

    if not found["ffmpeg"]:
        raise FileNotFoundError(
            "ffmpeg not found on PATH. Install via `winget install Gyan.FFmpeg` "
            "or use OBS Studio / NVIDIA App auto-recording into release/raw_video/."
        )
    if not exe_path or not exe_path.is_file():
        raise FileNotFoundError(f"Target game executable not found for --record-session: {exe_path}")

    rec_proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    t0 = time.monotonic()
    try:
        game_proc = subprocess.Popen([str(exe_path)], cwd=str(exe_path.parent))
        game_rc = game_proc.wait()
        # Handle SteamAPI_RestartAppIfNecessary: if initial launcher exits quickly and Steam re-spawns the game exe, wait for it
        if time.monotonic() - t0 < 8.0:
            time.sleep(2.5)
            while is_process_running(exe_path.name):
                time.sleep(1.5)
    finally:
        # Gracefully finalize MP4 moov atom via ffmpeg 'q'
        if rec_proc.poll() is None:
            try:
                if rec_proc.stdin:
                    rec_proc.stdin.write("q\n")
                    rec_proc.stdin.flush()
                rec_proc.wait(timeout=15)
            except Exception:
                rec_proc.terminate()
                try:
                    rec_proc.wait(timeout=5)
                except Exception:
                    rec_proc.kill()

    elapsed = round(time.monotonic() - t0, 1)
    pruned = prune_raw_recordings(raw_dir, max_keep=max_keep)
    exists = out_mp4.is_file() and out_mp4.stat().st_size > 0
    return {
        "recorded": exists,
        "skipped": False,
        "dry_run": False,
        "game_exit_code": game_rc,
        "duration_sec": elapsed,
        "encoder": "h264_nvenc" if use_nvenc else "libx264",
        "output": str(out_mp4) if exists else "",
        "size_mb": round(out_mp4.stat().st_size / (1024 * 1024), 2) if exists else 0.0,
        "pruned_old_files": pruned,
    }


def _resolve_target_process_name(
    release_dir: Path,
    *,
    exe_path: Path | None = None,
    process_name: str = "",
) -> str:
    """Resolve target game executable name (e.g. `Off-Peak Steam 2.0.exe`) for Steam-launch watching."""
    if process_name.strip():
        return Path(process_name.strip()).name
    if exe_path:
        return exe_path.name
    rel = release_dir.resolve()
    manifest_p = rel / "package" / "manifest.json"
    if manifest_p.is_file():
        try:
            m = json.loads(manifest_p.read_text(encoding="utf-8-sig"))
            ex = str(m.get("expected_exe") or "").strip()
            if ex:
                return Path(ex).name
        except Exception:
            pass
    tp = rel.parent / "TARGET_PROFILE.md"
    if tp.is_file():
        txt = tp.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"Target executable:\s*`([^`]+)`", txt)
        if m:
            return Path(m.group(1).strip()).name
    raise ValueError("Cannot infer game process name; pass --process <game.exe> or --exe <path>.")


def _resolve_target_exe_path(release_dir: Path, exe_path: Path | None = None) -> Path:
    """Resolve player VR entry path: explicit --exe, companion mod/scripts/launch_vr*.cmd/.bat, or TARGET_PROFILE.md."""
    if exe_path:
        return exe_path.resolve()
    game_root = release_dir.resolve().parent
    scripts_dir = game_root / "mod" / "scripts"
    if scripts_dir.is_dir():
        for name in ("launch_vr_dx11.cmd", "launch_vr.cmd", "launch_vr.bat"):
            cand = scripts_dir / name
            if cand.is_file():
                return cand.resolve()
    tp = game_root / "TARGET_PROFILE.md"
    if tp.is_file():
        txt = tp.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"Target executable:\s*`([^`]+)`", txt)
        if m:
            cand = Path(m.group(1).strip())
            if cand.is_file():
                return cand.resolve()
    raise FileNotFoundError("Cannot infer target game executable path; pass --exe <path-to-game.exe>.")


def _default_desktop_dir() -> Path:
    return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"


def _launcher_filename(slug: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", slug.strip()) or "game"
    return f"Playtest_{safe}_VR_Record.bat"


def create_desktop_playtest_launcher(
    release_dir: Path,
    *,
    exe_path: Path | None = None,
    desktop_dir: Path | None = None,
    fps: int = 60,
    width: int = 1920,
    max_keep: int = 3,
    force: bool = False,
) -> dict[str, Any]:
    """Create a one-click Desktop .bat launcher for pre-release playtest + auto-recording.
    Automatically refuses to create once RELEASE_PERMISSION.md is APPROVED (unless force=True)."""
    rel = release_dir.resolve()
    allowed, reason = should_prerelease_record(rel)
    if not allowed and not force:
        return {
            "created": False,
            "skipped": True,
            "reason": reason,
            "launcher_path": "",
        }

    resolved_exe = _resolve_target_exe_path(rel, exe_path=exe_path)
    slug = rel.parent.name
    desk = (desktop_dir or _default_desktop_dir()).resolve()
    desk.mkdir(parents=True, exist_ok=True)
    bat_path = desk / _launcher_filename(slug)

    py_exe = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
    py_str = str(py_exe if py_exe.is_file() else "python")
    vrmod_py = str(REPO_ROOT / "vrmod.py")

    content = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        f"title VRModmaker Pre-Release Playtest + Auto-Record ({slug})\r\n"
        f"echo ============================================================\r\n"
        f"echo  VRModmaker Pre-Release Playtest Launcher ({slug})\r\n"
        f"echo  - Launches game and auto-records 1080p60 PC footage\r\n"
        f"echo  - Stops recording automatically when the game exits\r\n"
        f"echo  - Auto-disables recording once the mod is released\r\n"
        f"echo ============================================================\r\n"
        f"echo.\r\n"
        f"\"{py_str}\" \"{vrmod_py}\" release-media \"{slug}\" --record-session "
        f"--release-dir \"{rel}\" --exe \"{resolved_exe}\" --fps {fps} --width {width} --max-keep {max_keep}\r\n"
        f"echo.\r\n"
        f"echo Done! Video saved under: {rel / 'raw_video'}\r\n"
        f"pause\r\n"
    )
    bat_path.write_text(content, encoding="utf-8")
    return {
        "created": True,
        "skipped": False,
        "launcher_path": str(bat_path),
        "exe_path": str(resolved_exe),
        "raw_video_dir": str(rel / "raw_video"),
    }


def remove_desktop_playtest_launcher(
    release_dir: Path,
    *,
    desktop_dir: Path | None = None,
) -> dict[str, Any]:
    """Remove the pre-release Desktop playtest-record launcher once the mod is released."""
    slug = release_dir.resolve().parent.name
    desk = (desktop_dir or _default_desktop_dir()).resolve()
    bat_path = desk / _launcher_filename(slug)
    if bat_path.is_file():
        bat_path.unlink()
        return {"removed": True, "launcher_path": str(bat_path)}
    return {"removed": False, "launcher_path": str(bat_path)}


def is_process_running(process_name: str) -> bool:
    """Return True if a Windows process with exact IMAGENAME `process_name` is running."""
    name = Path(process_name).name
    if not name:
        return False
    cp = subprocess.run(
        ["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if cp.returncode != 0:
        return False
    low = name.lower()
    for line in (cp.stdout or "").splitlines():
        if f'"{low}"' in line.lower():
            return True
    return False


def watch_and_record_prerelease(
    release_dir: Path,
    *,
    exe_path: Path | None = None,
    process_name: str = "",
    window_title: str = "",
    fps: int = 60,
    width: int = 1920,
    max_keep: int = 3,
    poll_interval: float = 2.0,
    once: bool = False,
    force: bool = False,
    dry_run: bool = False,
    process_checker: Callable[[str], bool] | None = None,
) -> dict[str, Any]:
    """Background Steam-launch watcher: auto-records whenever the player launches the game from Steam,
    finalizes MP4 on game exit, and auto-exits once RELEASE_PERMISSION.md becomes APPROVED."""
    rel = release_dir.resolve()
    allowed, reason = should_prerelease_record(rel)
    if not allowed and not force:
        return {
            "watched": False,
            "skipped": True,
            "reason": reason,
            "recordings": [],
        }

    proc_name = _resolve_target_process_name(rel, exe_path=exe_path, process_name=process_name)
    found = find_ffmpeg()
    ffmpeg_bin = found["ffmpeg"] or "ffmpeg"
    use_nvenc = bool(found["ffmpeg"] and _ffmpeg_supports_encoder(ffmpeg_bin, "h264_nvenc"))

    if dry_run:
        return {
            "watched": False,
            "skipped": False,
            "dry_run": True,
            "reason": reason,
            "process_name": proc_name,
            "ffmpeg_found": bool(found["ffmpeg"]),
            "encoder": "h264_nvenc" if use_nvenc else "libx264",
            "raw_video_dir": str(rel / "raw_video"),
            "once": once,
        }

    if not found["ffmpeg"]:
        raise FileNotFoundError(
            "ffmpeg not found on PATH. Install via `winget install Gyan.FFmpeg` first."
        )

    raw_dir = rel / "raw_video"
    raw_dir.mkdir(parents=True, exist_ok=True)
    slug = rel.parent.name
    vcodec_args = (
        ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20"]
        if use_nvenc
        else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]
    )
    grab_input = f"title={window_title}" if window_title else "desktop"
    check_fn = process_checker or is_process_running

    recordings: list[dict[str, Any]] = []
    rec_proc: subprocess.Popen[str] | None = None
    cur_out: Path | None = None
    cur_t0 = 0.0

    def _stop_current_recording() -> None:
        nonlocal rec_proc, cur_out, cur_t0
        if rec_proc is None:
            return
        if rec_proc.poll() is None:
            try:
                if rec_proc.stdin:
                    rec_proc.stdin.write("q\n")
                    rec_proc.stdin.flush()
                rec_proc.wait(timeout=15)
            except Exception:
                rec_proc.terminate()
                try:
                    rec_proc.wait(timeout=5)
                except Exception:
                    rec_proc.kill()
        elapsed = round(time.monotonic() - cur_t0, 1)
        pruned = prune_raw_recordings(raw_dir, max_keep=max_keep)
        if cur_out and cur_out.is_file() and cur_out.stat().st_size > 0:
            recordings.append(
                {
                    "output": str(cur_out),
                    "duration_sec": elapsed,
                    "size_mb": round(cur_out.stat().st_size / (1024 * 1024), 2),
                    "pruned_old_files": pruned,
                }
            )
        rec_proc = None
        cur_out = None

    try:
        while True:
            if not force:
                ok_now, stop_reason = should_prerelease_record(rel)
                if not ok_now:
                    _stop_current_recording()
                    return {
                        "watched": True,
                        "stopped_reason": stop_reason,
                        "process_name": proc_name,
                        "recordings": recordings,
                    }

            running = check_fn(proc_name)
            if running and rec_proc is None:
                # Give game 2s to bring up main window before capturing
                time.sleep(2.0)
                if not check_fn(proc_name):
                    continue
                stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
                cur_out = raw_dir / f"{slug}_playtest_{stamp}.mp4"
                cmd = [
                    ffmpeg_bin,
                    "-y",
                    "-f",
                    "gdigrab",
                    "-framerate",
                    str(fps),
                    "-draw_mouse",
                    "0",
                    "-i",
                    grab_input,
                    "-vf",
                    f"scale='min({width},iw)':-2",
                    *vcodec_args,
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    str(cur_out),
                ]
                rec_proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                cur_t0 = time.monotonic()
            elif not running and rec_proc is not None:
                _stop_current_recording()
                if once:
                    return {
                        "watched": True,
                        "stopped_reason": "recorded_once",
                        "process_name": proc_name,
                        "recordings": recordings,
                    }
            time.sleep(max(0.2, poll_interval))
    except KeyboardInterrupt:
        _stop_current_recording()
        return {
            "watched": True,
            "stopped_reason": "interrupted",
            "process_name": proc_name,
            "recordings": recordings,
        }


def _require_ffmpeg() -> tuple[str, str | None]:
    found = find_ffmpeg()
    if not found["ffmpeg"]:
        raise FileNotFoundError(
            "ffmpeg not found on PATH. Install it once via `winget install Gyan.FFmpeg` "
            "(or put ffmpeg.exe on PATH) before running release-media encoding."
        )
    return found["ffmpeg"], found["ffprobe"]


def parse_timestamp(value: str | int | float) -> float:
    """Parse seconds from float/int or `MM:SS` / `HH:MM:SS(.ms)` string."""
    if isinstance(value, (int, float)):
        if value < 0:
            raise ValueError(f"Timestamp must be non-negative, got {value!r}")
        return float(value)
    s = str(value).strip()
    if not s:
        raise ValueError("Empty timestamp")
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        return float(s)
    parts = s.split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60.0 + float(parts[1])
    if len(parts) == 3:
        return int(parts[0]) * 3600.0 + int(parts[1]) * 60.0 + float(parts[2])
    raise ValueError(f"Unsupported timestamp format: {value!r} (use seconds, MM:SS, or HH:MM:SS)")


def format_chapter_time(seconds: float) -> str:
    """Format seconds as YouTube chapter timestamp (`MM:SS` or `H:MM:SS`)."""
    sec = max(0, int(round(seconds)))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def probe_video(video_path: Path) -> dict[str, Any]:
    """Inspect a local video file with ffprobe and return dimensions, fps, duration, and size."""
    vp = video_path.resolve()
    if not vp.is_file():
        raise FileNotFoundError(f"Video file not found: {vp}")
    _, ffprobe = _require_ffmpeg()
    if not ffprobe:
        return {
            "path": str(vp),
            "size_bytes": vp.stat().st_size,
            "probed": False,
        }
    cp = subprocess.run(
        [
            ffprobe,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(vp),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if cp.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {vp}: {cp.stderr.strip()}")
    data = json.loads(cp.stdout or "{}")
    streams = data.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = data.get("format") or {}
    fps_raw = str(v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate") or "0/1")
    fps = 0.0
    if "/" in fps_raw:
        num, den = fps_raw.split("/", 1)
        if float(den or 0) > 0:
            fps = round(float(num) / float(den), 2)
    return {
        "path": str(vp),
        "size_bytes": vp.stat().st_size,
        "probed": True,
        "duration_sec": round(float(fmt.get("duration") or v_stream.get("duration") or 0.0), 2),
        "width": int(v_stream.get("width") or 0),
        "height": int(v_stream.get("height") or 0),
        "fps": fps,
        "video_codec": v_stream.get("codec_name") or "",
        "has_audio": a_stream is not None,
    }


def make_gif(
    video_path: Path,
    out_gif: Path,
    *,
    start: str | float = 0.0,
    duration: float = 5.0,
    width: int = 680,
    fps: int = 12,
    max_mb: float = 8.0,
    auto_fit: bool = True,
) -> dict[str, Any]:
    """Create a 2-pass palette-optimized looping GIF sized for GitHub READMEs."""
    vp = video_path.resolve()
    if not vp.is_file():
        raise FileNotFoundError(f"Source video not found: {vp}")
    ffmpeg, _ = _require_ffmpeg()

    start_sec = parse_timestamp(start)
    dur_sec = float(duration)
    if dur_sec <= 0:
        raise ValueError(f"GIF duration must be > 0, got {duration}")

    out_gif = out_gif.resolve()
    out_gif.parent.mkdir(parents=True, exist_ok=True)
    limit_bytes = int(max_mb * 1024 * 1024)

    attempts = [(width, fps)]
    if auto_fit:
        attempts.extend(
            [
                (min(width, 600), min(fps, 10)),
                (min(width, 480), min(fps, 8)),
            ]
        )

    final_w, final_fps = width, fps
    size_bytes = 0
    for cur_w, cur_fps in attempts:
        with tempfile.TemporaryDirectory(prefix="vrmod_gif_") as tmp:
            palette = Path(tmp) / "palette.png"
            vf_base = f"fps={cur_fps},scale={cur_w}:-1:flags=lanczos"
            p1 = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-ss",
                    f"{start_sec:.3f}",
                    "-t",
                    f"{dur_sec:.3f}",
                    "-i",
                    str(vp),
                    "-vf",
                    f"{vf_base},palettegen=stats_mode=diff",
                    str(palette),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if p1.returncode != 0:
                raise RuntimeError(f"ffmpeg palettegen failed: {p1.stderr.strip()[-400:]}")

            p2 = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-ss",
                    f"{start_sec:.3f}",
                    "-t",
                    f"{dur_sec:.3f}",
                    "-i",
                    str(vp),
                    "-i",
                    str(palette),
                    "-lavfi",
                    f"{vf_base}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle",
                    "-loop",
                    "0",
                    str(out_gif),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if p2.returncode != 0:
                raise RuntimeError(f"ffmpeg paletteuse failed: {p2.stderr.strip()[-400:]}")

        size_bytes = out_gif.stat().st_size
        final_w, final_fps = cur_w, cur_fps
        if size_bytes <= limit_bytes:
            break

    return {
        "output": str(out_gif),
        "start_sec": start_sec,
        "duration_sec": dur_sec,
        "width": final_w,
        "fps": final_fps,
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / (1024 * 1024), 2),
        "within_github_limit": size_bytes <= GITHUB_GIF_HARD_LIMIT_BYTES,
    }


def make_highlight_clip(
    video_path: Path,
    out_mp4: Path,
    *,
    segments: list[tuple[float, float]],
    width: int = 1920,
    crf: int = 20,
) -> dict[str, Any]:
    """Cut and concatenate one or more (start_sec, duration_sec) segments into a 1080p H.264/AAC MP4."""
    vp = video_path.resolve()
    if not vp.is_file():
        raise FileNotFoundError(f"Source video not found: {vp}")
    if not segments:
        raise ValueError("segments must contain at least one (start_sec, duration_sec) pair")
    ffmpeg, _ = _require_ffmpeg()

    out_mp4 = out_mp4.resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="vrmod_clip_") as tmp:
        tmp_dir = Path(tmp)
        part_paths: list[Path] = []
        for idx, (s_sec, d_sec) in enumerate(segments, start=1):
            if d_sec <= 0:
                raise ValueError(f"Segment #{idx} duration must be > 0")
            part = tmp_dir / f"part_{idx:02d}.mp4"
            cmd = [
                ffmpeg,
                "-y",
                "-ss",
                f"{s_sec:.3f}",
                "-t",
                f"{d_sec:.3f}",
                "-i",
                str(vp),
                "-vf",
                f"scale='min({width},iw)':-2",
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                str(crf),
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                str(part),
            ]
            cp = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if cp.returncode != 0:
                raise RuntimeError(f"ffmpeg segment #{idx} encode failed: {cp.stderr.strip()[-400:]}")
            part_paths.append(part)

        if len(part_paths) == 1:
            shutil.copy2(part_paths[0], out_mp4)
        else:
            concat_txt = tmp_dir / "concat.txt"
            concat_txt.write_text(
                "\n".join(f"file '{p.as_posix()}'" for p in part_paths) + "\n",
                encoding="utf-8",
            )
            cp = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(concat_txt),
                    "-c",
                    "copy",
                    "-movflags",
                    "+faststart",
                    str(out_mp4),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if cp.returncode != 0:
                raise RuntimeError(f"ffmpeg concat failed: {cp.stderr.strip()[-400:]}")

    total_dur = round(sum(d for _, d in segments), 2)
    size_bytes = out_mp4.stat().st_size
    return {
        "output": str(out_mp4),
        "segment_count": len(segments),
        "duration_sec": total_dur,
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / (1024 * 1024), 2),
    }


def extract_thumbnail(
    video_path: Path,
    out_img: Path,
    *,
    at_sec: str | float = 5.0,
    width: int = 1280,
) -> dict[str, Any]:
    """Extract a crisp 16:9 thumbnail frame for YouTube / Steam / Bilibili."""
    vp = video_path.resolve()
    if not vp.is_file():
        raise FileNotFoundError(f"Source video not found: {vp}")
    ffmpeg, _ = _require_ffmpeg()

    ts = parse_timestamp(at_sec)
    out_img = out_img.resolve()
    out_img.parent.mkdir(parents=True, exist_ok=True)

    cp = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-ss",
            f"{ts:.3f}",
            "-i",
            str(vp),
            "-vframes",
            "1",
            "-vf",
            f"scale={width}:-2:flags=lanczos",
            "-q:v",
            "2",
            str(out_img),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if cp.returncode != 0:
        raise RuntimeError(f"ffmpeg thumbnail extract failed: {cp.stderr.strip()[-400:]}")
    return {
        "output": str(out_img),
        "at_sec": ts,
        "size_bytes": out_img.stat().st_size,
    }


def init_media_plan_template(release_dir: Path, source_video: Path | None = None, *, force: bool = False) -> Path:
    """Create a starter release/media/media_plan.json for AI-guided highlight & GIF clipping."""
    rel = release_dir.resolve()
    media_dir = rel / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    plan_path = media_dir / "media_plan.json"
    if plan_path.exists() and not force:
        return plan_path

    manifest_path = rel / "package" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig")) if manifest_path.is_file() else {}
    game_name = str(manifest.get("game_name") or rel.parent.name)
    slug = str(manifest.get("game_slug") or rel.parent.name)
    mod_ver = str(manifest.get("mod_version") or "1.0.0")

    src_str = str(source_video.resolve()) if source_video else str((rel / "raw_video" / "gameplay.mp4").resolve())
    template = {
        "_comment": (
            "Inspect the raw PC gameplay video first, fill exact highlight timestamps below, "
            "then run `vrmod.py release-media <slug> --build`."
        ),
        "source_video": src_str,
        "gifs": [
            {
                "name": "vr_showcase_overview.gif",
                "start": "00:10",
                "duration": 5.0,
                "width": 680,
                "fps": 12,
                "caption_en": f"{game_name} in 6DoF PCVR — 1:1 scale & tracked VR hands",
                "caption_zh": f"《{game_name}》6DoF PCVR 实机演示 — 1:1 空间尺度与体感双手",
            },
            {
                "name": "vr_showcase_interaction.gif",
                "start": "01:00",
                "duration": 5.0,
                "width": 680,
                "fps": 12,
                "caption_en": "Physical VR object interaction and menus",
                "caption_zh": "物理体感抓取交互与 VR 专属菜单",
            },
        ],
        "trailer": {
            "enabled": True,
            "out_name": f"{slug}-vrmod-v{mod_ver}-trailer.mp4",
            "width": 1920,
            "crf": 20,
            "segments": [
                {"start": "00:10", "duration": 12.0},
                {"start": "01:00", "duration": 15.0},
                {"start": "02:30", "duration": 15.0},
            ],
        },
        "full_video": {
            "enabled": True,
            "out_name": f"{slug}-vrmod-v{mod_ver}-gameplay.mp4",
            "width": 1920,
            "crf": 20,
            "segments": [
                {"start": "00:05", "duration": 300.0},
            ],
            "chapters": [
                {"time": "00:00", "title_en": "6DoF VR Overview & Tracked Hands", "title_zh": "6DoF 立体视野与体感双手"},
                {"time": "01:00", "title_en": "VR Interactions & Pickups", "title_zh": "体感抓取与世界交互"},
                {"time": "02:30", "title_en": "VR Menu & Comfort Settings", "title_zh": "VR 专属菜单与防晕设置"},
            ],
        },
        "thumbnail": {
            "enabled": True,
            "at_sec": "00:12",
            "out_name": "youtube_thumbnail.jpg",
            "width": 1280,
        },
    }
    plan_path.write_text(json.dumps(template, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return plan_path


def build_media_from_plan(
    release_dir: Path,
    *,
    plan_path: Path | None = None,
    owner: str | None = None,
) -> dict[str, Any]:
    """Execute media_plan.json to produce GitHub GIFs, trailer MP4, full gameplay MP4, thumbnail & YouTube metadata."""
    rel = release_dir.resolve()
    media_dir = rel / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    plan_file = (plan_path or (media_dir / "media_plan.json")).resolve()
    if not plan_file.is_file():
        raise FileNotFoundError(
            f"Media plan not found: {plan_file}. Run `vrmod.py release-media <slug> --init-plan --video <path>` first."
        )

    plan = json.loads(plan_file.read_text(encoding="utf-8-sig"))
    source_video = Path(str(plan.get("source_video") or "")).expanduser()
    if not source_video.is_absolute():
        source_video = (plan_file.parent / source_video).resolve()
    if not source_video.is_file():
        raise FileNotFoundError(f"Source PC recording not found: {source_video}")

    manifest_path = rel / "package" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig")) if manifest_path.is_file() else {}
    game_name = str(manifest.get("game_name") or rel.parent.name)
    repo_name = str(manifest.get("repo_name") or f"{rel.parent.name}-vrmod")
    mod_ver = str(manifest.get("mod_version") or "1.0.0")
    tag = f"v{mod_ver}"
    tested = manifest.get("tested_setup") if isinstance(manifest.get("tested_setup"), dict) else {}
    tested_str = " + ".join(
        x for x in (str(tested.get("gpu") or "").strip(), str(tested.get("headset") or "").strip(), str(tested.get("connection") or "").strip()) if x
    ) or "NVIDIA GeForce RTX 5080 + Meta Quest 3 + Virtual Desktop (VD / OpenXR VDXR)"

    _, perm_owner = _read_permission_meta(rel)
    resolved_owner = (owner or perm_owner or "OWNER").strip()
    repo_url = f"https://github.com/{resolved_owner}/{repo_name}"
    release_url = f"{repo_url}/releases/tag/{tag}"

    shots_dir = rel / "repo" / "docs" / "screenshots"
    shots_dir.mkdir(parents=True, exist_ok=True)

    gif_results: list[dict[str, Any]] = []
    for item in plan.get("gifs") or []:
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        if not name.lower().endswith(".gif"):
            name += ".gif"
        res = make_gif(
            source_video,
            shots_dir / name,
            start=item.get("start", 0.0),
            duration=float(item.get("duration", 5.0)),
            width=int(item.get("width", 680)),
            fps=int(item.get("fps", 12)),
            max_mb=float(item.get("max_mb", 8.0)),
        )
        res["name"] = name
        res["caption_en"] = str(item.get("caption_en") or "")
        res["caption_zh"] = str(item.get("caption_zh") or "")
        gif_results.append(res)

    trailer_res: dict[str, Any] | None = None
    tr_cfg = plan.get("trailer")
    if isinstance(tr_cfg, dict) and tr_cfg.get("enabled", True) and tr_cfg.get("segments"):
        segs = [(parse_timestamp(s["start"]), float(s["duration"])) for s in tr_cfg["segments"]]
        trailer_res = make_highlight_clip(
            source_video,
            media_dir / str(tr_cfg.get("out_name") or f"{rel.parent.name}-trailer.mp4"),
            segments=segs,
            width=int(tr_cfg.get("width", 1920)),
            crf=int(tr_cfg.get("crf", 20)),
        )

    full_res: dict[str, Any] | None = None
    fv_cfg = plan.get("full_video")
    chapters: list[dict[str, str]] = []
    if isinstance(fv_cfg, dict):
        chapters = [c for c in (fv_cfg.get("chapters") or []) if isinstance(c, dict)]
        if fv_cfg.get("enabled", True) and fv_cfg.get("segments"):
            segs = [(parse_timestamp(s["start"]), float(s["duration"])) for s in fv_cfg["segments"]]
            full_res = make_highlight_clip(
                source_video,
                media_dir / str(fv_cfg.get("out_name") or f"{rel.parent.name}-gameplay.mp4"),
                segments=segs,
                width=int(fv_cfg.get("width", 1920)),
                crf=int(fv_cfg.get("crf", 20)),
            )

    thumb_res: dict[str, Any] | None = None
    th_cfg = plan.get("thumbnail")
    if isinstance(th_cfg, dict) and th_cfg.get("enabled", True):
        thumb_res = extract_thumbnail(
            source_video,
            media_dir / str(th_cfg.get("out_name") or "youtube_thumbnail.jpg"),
            at_sec=th_cfg.get("at_sec", 5.0),
            width=int(th_cfg.get("width", 1280)),
        )

    # Generate YouTube upload metadata JSON + Bilibili companion description
    chap_lines_en = [
        f"{format_chapter_time(parse_timestamp(c.get('time', '00:00')))} {c.get('title_en') or c.get('title') or 'Chapter'}"
        for c in chapters
    ]
    chap_lines_zh = [
        f"{format_chapter_time(parse_timestamp(c.get('time', '00:00')))} {c.get('title_zh') or c.get('title_en') or '章节'}"
        for c in chapters
    ]
    zh_patch = manifest.get("chinese_patch") if isinstance(manifest.get("chinese_patch"), dict) else {}
    zh_note_en = (
        f"\nChinese Localization Patch Support: {zh_patch.get('name')} ({zh_patch.get('url')}) — install the Chinese patch first, then install the VR Mod.\n"
        if zh_patch.get("supported") and zh_patch.get("url")
        else ""
    )

    yt_desc = (
        f"Free, open-source, unofficial 6DoF PCVR mod for {game_name} ({tag}) built for OpenXR.\n\n"
        f"Download (One-Click Installer): {release_url}\n"
        f"GitHub Repository: {repo_url}\n"
        f"Tested Setup: {tested_str}\n"
        f"{zh_note_en}"
    )
    if chap_lines_en:
        yt_desc += "\nChapters:\n" + "\n".join(chap_lines_en) + "\n"
    yt_desc += "\nUnofficial, free, non-commercial fan project. Feedback and bug reports welcome on GitHub Issues.\n"

    yt_meta = {
        "title": f"{game_name} VR Mod {tag} — Free 6DoF PCVR Gameplay (OpenXR, Tracked Hands)",
        "description": yt_desc.strip(),
        "tags": [
            game_name,
            f"{game_name} VR",
            "VR Mod",
            "PCVR",
            "OpenXR",
            "Flat2VR",
            "Quest 3",
            "Virtual Desktop",
            "6DoF VR",
        ],
        "categoryId": "20",  # Gaming
        "defaultLanguage": "en",
        "privacyStatus": "public",
        "madeForKids": False,
        "video_path": (full_res or trailer_res or {}).get("output", str(source_video)),
        "thumbnail_path": (thumb_res or {}).get("output", ""),
    }
    yt_meta_path = media_dir / "youtube_metadata.json"
    yt_meta_path.write_text(json.dumps(yt_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    bili_chapters = "\n".join(chap_lines_zh) if chap_lines_zh else "00:00 实机演示"
    (media_dir / "bilibili_video_notes.md").write_text(
        f"# 《{game_name}》免费 6DoF PCVR Mod {tag} 实机演示（Quest 3 + VD 实测）\n\n"
        f"- 下载与一键安装包：{release_url}\n"
        f"- GitHub 仓库：{repo_url}\n"
        f"- 实测环境：{tested_str}\n\n"
        f"## 时间轴章节\n{bili_chapters}\n",
        encoding="utf-8",
    )

    return {
        "media_dir": str(media_dir),
        "gifs": gif_results,
        "trailer": trailer_res,
        "full_video": full_res,
        "thumbnail": thumb_res,
        "youtube_metadata": str(yt_meta_path),
    }


def _load_youtube_client_info(
    client_secret_path: Path | None = None,
    config_path: Path | None = None,
) -> dict[str, str]:
    """Load OAuth client_id / client_secret from env vars, youtube_client_secret.json, or publish.local.json."""
    env_id = os.environ.get("VRMOD_YOUTUBE_CLIENT_ID", "").strip()
    env_sec = os.environ.get("VRMOD_YOUTUBE_CLIENT_SECRET", "").strip()
    if env_id and env_sec:
        return {"client_id": env_id, "client_secret": env_sec, "source": "env"}

    sec_file = (client_secret_path or DEFAULT_YOUTUBE_CLIENT_SECRET).resolve()
    if sec_file.is_file():
        data = json.loads(sec_file.read_text(encoding="utf-8-sig"))
        block = data.get("installed") or data.get("web") or data
        cid = str(block.get("client_id") or "").strip()
        csec = str(block.get("client_secret") or "").strip()
        if cid and csec:
            return {"client_id": cid, "client_secret": csec, "source": str(sec_file)}

    cfg_file = (config_path or DEFAULT_PROMO_CONFIG_PATH).resolve()
    if cfg_file.is_file():
        raw = json.loads(cfg_file.read_text(encoding="utf-8-sig"))
        yt = raw.get("youtube") if isinstance(raw.get("youtube"), dict) else {}
        cid = str(yt.get("client_id") or "").strip()
        csec = str(yt.get("client_secret") or "").strip()
        if cid and csec:
            return {"client_id": cid, "client_secret": csec, "source": str(cfg_file)}

    return {"client_id": "", "client_secret": "", "source": ""}


def _load_youtube_refresh_token(token_path: Path | None = None, config_path: Path | None = None) -> str:
    env_tok = os.environ.get("VRMOD_YOUTUBE_REFRESH_TOKEN", "").strip()
    if env_tok:
        return env_tok
    tf = (token_path or DEFAULT_YOUTUBE_TOKEN).resolve()
    if tf.is_file():
        data = json.loads(tf.read_text(encoding="utf-8-sig"))
        tok = str(data.get("refresh_token") or "").strip()
        if tok:
            return tok
    cfg_file = (config_path or DEFAULT_PROMO_CONFIG_PATH).resolve()
    if cfg_file.is_file():
        raw = json.loads(cfg_file.read_text(encoding="utf-8-sig"))
        yt = raw.get("youtube") if isinstance(raw.get("youtube"), dict) else {}
        tok = str(yt.get("refresh_token") or "").strip()
        if tok:
            return tok
    return ""


def check_youtube_config(
    *,
    client_secret_path: Path | None = None,
    token_path: Path | None = None,
    config_path: Path | None = None,
) -> dict[str, Any]:
    """Secret-safe readiness check for YouTube Data API v3 OAuth upload."""
    client = _load_youtube_client_info(client_secret_path, config_path)
    refresh = _load_youtube_refresh_token(token_path, config_path)
    missing: list[str] = []
    if not client["client_id"] or not client["client_secret"]:
        missing.append("youtube_client_secret.json (or VRMOD_YOUTUBE_CLIENT_ID + VRMOD_YOUTUBE_CLIENT_SECRET)")
    if not refresh:
        missing.append("youtube_token.json (run `vrmod.py release-media --youtube-auth` once)")
    return {
        "ready": len(missing) == 0,
        "client_configured": bool(client["client_id"] and client["client_secret"]),
        "client_source": client["source"] or "<unset>",
        "token_configured": bool(refresh),
        "missing": missing,
        "ffmpeg": find_ffmpeg(),
    }


def youtube_auth_interactive(
    *,
    client_secret_path: Path | None = None,
    token_path: Path | None = None,
    config_path: Path | None = None,
    http_request: HttpRequestFn = _default_http_request,
) -> dict[str, Any]:
    """Run local loopback OAuth 2.0 flow once and persist refresh_token to gitignored youtube_token.json."""
    client = _load_youtube_client_info(client_secret_path, config_path)
    if not client["client_id"] or not client["client_secret"]:
        raise ValueError(
            "YouTube OAuth client not configured. Download Desktop App OAuth JSON from Google Cloud Console "
            f"to {DEFAULT_YOUTUBE_CLIENT_SECRET} first."
        )

    captured: dict[str, str] = {}

    class _CallbackHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            params = urllib.parse.parse_qs(parsed.query)
            if "code" in params:
                captured["code"] = params["code"][0]
                msg = b"<html><body><h2>YouTube OAuth complete! You can close this tab.</h2></body></html>"
                self.send_response(200)
            else:
                captured["error"] = params.get("error", ["unknown"])[0]
                msg = b"<html><body><h2>YouTube OAuth cancelled or failed.</h2></body></html>"
                self.send_response(400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(msg)

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = http.server.HTTPServer(("127.0.0.1", 0), _CallbackHandler)
    port = server.server_address[1]
    redirect_uri = f"http://127.0.0.1:{port}"
    auth_query = urllib.parse.urlencode(
        {
            "client_id": client["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": YOUTUBE_UPLOAD_SCOPE,
            "access_type": "offline",
            "prompt": "consent",
        }
    )
    auth_url = f"{YOUTUBE_AUTH_URL}?{auth_query}"
    webbrowser.open(auth_url)

    server.timeout = 180.0
    server.handle_request()
    server.server_close()

    if "code" not in captured:
        raise RuntimeError(f"YouTube OAuth did not receive authorization code: {captured.get('error', 'timeout')}")

    form = urllib.parse.urlencode(
        {
            "code": captured["code"],
            "client_id": client["client_id"],
            "client_secret": client["client_secret"],
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    status, _, body = http_request(
        "POST",
        YOUTUBE_TOKEN_URL,
        form,
        {"Content-Type": "application/x-www-form-urlencoded"},
        30.0,
    )
    if status != 200:
        raise RuntimeError(f"YouTube token exchange failed (HTTP {status}): {body[:300]}")
    tok_data = json.loads(body)
    if not tok_data.get("refresh_token"):
        raise RuntimeError("Google did not return a refresh_token (ensure prompt=consent and retry).")

    out_tok = (token_path or DEFAULT_YOUTUBE_TOKEN).resolve()
    out_tok.write_text(
        json.dumps(
            {
                "refresh_token": tok_data["refresh_token"],
                "scope": tok_data.get("scope", YOUTUBE_UPLOAD_SCOPE),
                "token_type": tok_data.get("token_type", "Bearer"),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return {"ok": True, "token_path": str(out_tok), "scope": tok_data.get("scope", YOUTUBE_UPLOAD_SCOPE)}


def _refresh_youtube_access_token(
    client_id: str,
    client_secret: str,
    refresh_token: str,
    http_request: HttpRequestFn = _default_http_request,
) -> str:
    form = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
    ).encode("utf-8")
    status, _, body = http_request(
        "POST",
        YOUTUBE_TOKEN_URL,
        form,
        {"Content-Type": "application/x-www-form-urlencoded"},
        30.0,
    )
    if status != 200:
        raise RuntimeError(f"YouTube access token refresh failed (HTTP {status}): {body[:300]}")
    access = str(json.loads(body).get("access_token") or "").strip()
    if not access:
        raise RuntimeError("YouTube token refresh succeeded without access_token")
    return access


def upload_youtube_video(
    release_dir: Path,
    *,
    video_path: Path | None = None,
    metadata_path: Path | None = None,
    thumbnail_path: Path | None = None,
    privacy: str | None = None,
    client_secret_path: Path | None = None,
    token_path: Path | None = None,
    config_path: Path | None = None,
    confirm_human_approved: bool = False,
    dry_run: bool = False,
    http_request: HttpRequestFn = _default_http_request,
    chunk_size: int = 8 * 1024 * 1024,
) -> dict[str, Any]:
    """MANUAL-GATE ONLY: Upload video + optional thumbnail via YouTube Data API v3 resumable upload."""
    rel = release_dir.resolve()
    _require_human_approval(rel, confirm_human_approved=confirm_human_approved)

    media_dir = rel / "media"
    meta_file = (metadata_path or (media_dir / "youtube_metadata.json")).resolve()
    if not meta_file.is_file():
        raise FileNotFoundError(
            f"YouTube metadata not found: {meta_file}. Run `vrmod.py release-media <slug> --build` first."
        )
    meta = json.loads(meta_file.read_text(encoding="utf-8-sig"))

    vp = Path(video_path or meta.get("video_path") or "").expanduser()
    if not vp.is_absolute():
        vp = (media_dir / vp).resolve()
    if not vp.is_file():
        raise FileNotFoundError(f"Video to upload not found: {vp}")

    tp: Path | None = None
    raw_tp = thumbnail_path or meta.get("thumbnail_path")
    if raw_tp:
        cand_tp = Path(raw_tp).expanduser()
        if not cand_tp.is_absolute():
            cand_tp = (media_dir / cand_tp).resolve()
        if cand_tp.is_file():
            tp = cand_tp

    eff_privacy = (privacy or str(meta.get("privacyStatus") or "public")).strip().lower()
    if eff_privacy not in {"public", "unlisted", "private"}:
        raise ValueError(f"Invalid YouTube privacy status: {eff_privacy!r}")

    cfg_status = check_youtube_config(
        client_secret_path=client_secret_path,
        token_path=token_path,
        config_path=config_path,
    )
    file_size = vp.stat().st_size

    if dry_run:
        return {
            "platform": "youtube",
            "dry_run": True,
            "ready": cfg_status["ready"],
            "missing": cfg_status["missing"],
            "title": meta.get("title", ""),
            "privacy": eff_privacy,
            "video_path": str(vp),
            "size_mb": round(file_size / (1024 * 1024), 2),
            "thumbnail_path": str(tp) if tp else "",
        }

    if not cfg_status["ready"]:
        raise ValueError(f"YouTube upload not configured: {', '.join(cfg_status['missing'])}")

    client = _load_youtube_client_info(client_secret_path, config_path)
    refresh = _load_youtube_refresh_token(token_path, config_path)
    access_token = _refresh_youtube_access_token(
        client["client_id"],
        client["client_secret"],
        refresh,
        http_request=http_request,
    )

    body_obj = {
        "snippet": {
            "title": str(meta.get("title") or "VR Mod Gameplay")[:100],
            "description": str(meta.get("description") or "")[:5000],
            "tags": [str(t) for t in (meta.get("tags") or [])][:30],
            "categoryId": str(meta.get("categoryId") or "20"),
            "defaultLanguage": str(meta.get("defaultLanguage") or "en"),
        },
        "status": {
            "privacyStatus": eff_privacy,
            "selfDeclaredMadeForKids": bool(meta.get("madeForKids", False)),
        },
    }
    init_body = json.dumps(body_obj, ensure_ascii=False).encode("utf-8")
    init_status, init_headers, init_resp = http_request(
        "POST",
        YOUTUBE_RESUMABLE_UPLOAD_URL,
        init_body,
        {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(file_size),
            "X-Upload-Content-Type": "video/mp4",
        },
        60.0,
    )
    if init_status not in (200, 201):
        raise RuntimeError(f"YouTube resumable upload init failed (HTTP {init_status}): {init_resp[:300]}")

    upload_url = init_headers.get("location", "").strip()
    if not upload_url:
        raise RuntimeError("YouTube resumable upload init response missing Location header")

    # Stream video in chunks (safe for 10-minute 1080p MP4s without loading whole file in RAM)
    uploaded_resp: dict[str, Any] = {}
    with vp.open("rb") as fh:
        offset = 0
        while offset < file_size:
            data = fh.read(chunk_size)
            if not data:
                break
            end = offset + len(data) - 1
            st, _, resp_txt = http_request(
                "PUT",
                upload_url,
                data,
                {
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(data)),
                    "Content-Range": f"bytes {offset}-{end}/{file_size}",
                },
                300.0,
            )
            if st == 308:
                offset = end + 1
                continue
            if st in (200, 201):
                uploaded_resp = json.loads(resp_txt or "{}")
                offset = end + 1
                break
            raise RuntimeError(f"YouTube chunk upload failed at byte {offset} (HTTP {st}): {resp_txt[:300]}")

    video_id = str(uploaded_resp.get("id") or "").strip()
    if not video_id:
        raise RuntimeError(f"YouTube upload completed without video id: {uploaded_resp}")
    watch_url = f"https://youtu.be/{video_id}"

    thumb_ok = False
    if tp:
        mime = "image/png" if tp.suffix.lower() == ".png" else "image/jpeg"
        t_bytes = tp.read_bytes()
        t_st, _, _ = http_request(
            "POST",
            YOUTUBE_THUMBNAIL_URL_TMPL.format(video_id=video_id),
            t_bytes,
            {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": mime,
                "Content-Length": str(len(t_bytes)),
            },
            60.0,
        )
        thumb_ok = t_st in (200, 201)

    result = {
        "platform": "youtube",
        "dry_run": False,
        "ok": True,
        "video_id": video_id,
        "url": watch_url,
        "privacy": eff_privacy,
        "thumbnail_uploaded": thumb_ok,
        "title": body_obj["snippet"]["title"],
    }
    media_dir.mkdir(parents=True, exist_ok=True)
    (media_dir / "youtube_published.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return result
