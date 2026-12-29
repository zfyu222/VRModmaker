"""Manual-gate social announcement generator & Reddit/Discord publisher.

Uses Python standard library ONLY (zero third-party packages).
Supports:
  - Generating ready-to-post promo bundles under games/<slug>/release/promo/
    (Reddit Markdown/JSON, Discord Webhook Embed JSON, Flat2VR Discord copy-paste
    Markdown, Steam Guide EN/ZH BBCode, and Chinese Bilibili/community copy).
  - Official Reddit OAuth2 (`script` app) posting via https://oauth.reddit.com/api/submit.
  - Official Discord Webhook posting via https://discord.com/api/webhooks/...
  - Hard manual gate: live posting requires RELEASE_PERMISSION.md == APPROVED
    AND explicit --confirm-human-approved (preview first with --dry-run).
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from .paths import REPO_ROOT

DEFAULT_PROMO_CONFIG_PATH = REPO_ROOT / "publish.local.json"
DEFAULT_SUBREDDITS = ("flat2vr", "pcvr", "virtualreality")

_VALID_DISCORD_PREFIXES = (
    "https://discord.com/api/webhooks/",
    "https://discordapp.com/api/webhooks/",
    "https://canary.discord.com/api/webhooks/",
    "https://ptb.discord.com/api/webhooks/",
)

HttpPostFn = Callable[[str, bytes, dict[str, str], float], tuple[int, str]]


def _default_http_post(
    url: str,
    body: bytes,
    headers: dict[str, str],
    timeout: float = 20.0,
) -> tuple[int, str]:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return int(resp.status), raw
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
        return int(exc.code), err_body


def mask_webhook_url(url: str) -> str:
    """Redact the secret token portion of a Discord webhook URL for safe logging."""
    m = re.match(r"^(https://[^/]+/api/webhooks/\d+)/([^?]+)(\?.*)?$", url.strip())
    if not m:
        return "<invalid-webhook-url>"
    token = m.group(2)
    tail = token[-4:] if len(token) > 4 else "****"
    return f"{m.group(1)}/****{tail}"


def _read_permission_meta(release_dir: Path) -> tuple[str, str]:
    """Return (status, github_owner) parsed from RELEASE_PERMISSION.md."""
    perm_file = release_dir / "RELEASE_PERMISSION.md"
    if not perm_file.is_file():
        return "MISSING", ""
    txt = perm_file.read_text(encoding="utf-8", errors="replace")
    m_st = re.search(r"^\s*-\s*Status:\s*([A-Za-z_]+)", txt, re.MULTILINE | re.IGNORECASE)
    m_repo = re.search(r"^\s*-\s*Target GitHub repo:\s*([^\s/]+)/([^\s]+)", txt, re.MULTILINE | re.IGNORECASE)
    status = m_st.group(1).strip().upper() if m_st else "UNKNOWN"
    owner = m_repo.group(1).strip() if m_repo else ""
    if owner.startswith("<"):
        owner = ""
    return status, owner


def _require_human_approval(release_dir: Path, *, confirm_human_approved: bool) -> None:
    if not confirm_human_approved:
        raise ValueError(
            "Refusing to post publicly without --confirm-human-approved. "
            "Run with --dry-run first, and only post after explicit human confirmation."
        )
    status, _ = _read_permission_meta(release_dir)
    if status != "APPROVED":
        raise ValueError(
            f"Manual gate blocked: {release_dir / 'RELEASE_PERMISSION.md'} has Status={status!r} "
            "(must be APPROVED after human acceptance)."
        )


def load_promo_config(config_path: Path | None = None) -> dict[str, Any]:
    """Load optional local publish config merged with VRMOD_* environment variables."""
    cfg_file = (config_path or DEFAULT_PROMO_CONFIG_PATH).resolve()
    raw: dict[str, Any] = {}
    if cfg_file.is_file():
        loaded = json.loads(cfg_file.read_text(encoding="utf-8-sig"))
        if isinstance(loaded, dict):
            raw = loaded

    r_raw = raw.get("reddit") if isinstance(raw.get("reddit"), dict) else {}
    d_raw = raw.get("discord") if isinstance(raw.get("discord"), dict) else {}

    reddit_client_id = (os.environ.get("VRMOD_REDDIT_CLIENT_ID") or str(r_raw.get("client_id") or "")).strip()
    reddit_client_secret = (os.environ.get("VRMOD_REDDIT_CLIENT_SECRET") or str(r_raw.get("client_secret") or "")).strip()
    reddit_username = (os.environ.get("VRMOD_REDDIT_USERNAME") or str(r_raw.get("username") or "")).strip()
    reddit_password = (os.environ.get("VRMOD_REDDIT_PASSWORD") or str(r_raw.get("password") or "")).strip()

    raw_subs = r_raw.get("subreddits")
    if isinstance(raw_subs, list) and raw_subs:
        subreddits = [str(s).strip().lstrip("r/").strip() for s in raw_subs if str(s).strip()]
    else:
        subreddits = list(DEFAULT_SUBREDDITS)

    ua = str(r_raw.get("user_agent") or "").strip()
    if not ua or "<" in ua:
        ua_user = reddit_username or "vrmodmaker"
        ua = f"VRModmakerReleaseBot/1.0 (by /u/{ua_user})"

    # Discord webhooks: combine env var (comma-separated) + optional local config list
    webhooks: list[str] = []
    env_wh = os.environ.get("VRMOD_DISCORD_WEBHOOK_URL", "").strip()
    if env_wh:
        for part in env_wh.split(","):
            u = part.strip()
            if u and u not in webhooks:
                webhooks.append(u)
    cfg_wh_single = str(d_raw.get("webhook_url") or "").strip()
    if cfg_wh_single and cfg_wh_single not in webhooks:
        webhooks.append(cfg_wh_single)
    cfg_wh_list = d_raw.get("webhook_urls")
    if isinstance(cfg_wh_list, list):
        for item in cfg_wh_list:
            u = str(item or "").strip()
            if u and u not in webhooks:
                webhooks.append(u)

    return {
        "config_path": str(cfg_file),
        "config_exists": cfg_file.is_file(),
        "reddit": {
            "enabled": bool(r_raw.get("enabled", True)),
            "client_id": reddit_client_id,
            "client_secret": reddit_client_secret,
            "username": reddit_username,
            "password": reddit_password,
            "subreddits": subreddits,
            "flair": str(r_raw.get("flair") or "").strip(),
            "user_agent": ua,
        },
        "discord": {
            "enabled": bool(d_raw.get("enabled", True)),
            "webhook_urls": webhooks,
            "username": str(d_raw.get("username") or "VRModmaker Releases").strip(),
        },
    }


def check_promo_config(config_path: Path | None = None) -> dict[str, Any]:
    """Return a secret-safe readiness report for Reddit and Discord credentials."""
    cfg = load_promo_config(config_path)
    r = cfg["reddit"]
    d = cfg["discord"]

    r_missing = [
        env_name
        for env_name, val in (
            ("VRMOD_REDDIT_CLIENT_ID", r["client_id"]),
            ("VRMOD_REDDIT_CLIENT_SECRET", r["client_secret"]),
            ("VRMOD_REDDIT_USERNAME", r["username"]),
            ("VRMOD_REDDIT_PASSWORD", r["password"]),
        )
        if not val
    ]
    valid_wh = [u for u in d["webhook_urls"] if u.startswith(_VALID_DISCORD_PREFIXES)]
    invalid_wh = [u for u in d["webhook_urls"] if not u.startswith(_VALID_DISCORD_PREFIXES)]

    return {
        "config_path": cfg["config_path"],
        "config_exists": cfg["config_exists"],
        "reddit": {
            "ready": len(r_missing) == 0,
            "enabled": r["enabled"],
            "subreddits": r["subreddits"],
            "username": r["username"] or "<unset>",
            "missing": r_missing,
        },
        "discord": {
            "ready": len(valid_wh) > 0 and len(invalid_wh) == 0,
            "enabled": d["enabled"],
            "webhook_count": len(valid_wh),
            "webhooks_masked": [mask_webhook_url(u) for u in valid_wh],
            "invalid_webhook_count": len(invalid_wh),
            "missing": [] if valid_wh else ["VRMOD_DISCORD_WEBHOOK_URL"],
        },
    }


def _md_to_bbcode(text: str) -> str:
    """Convert inline Markdown (**bold**, `code`) into Steam BBCode."""
    out = re.sub(r"\*\*(.+?)\*\*", r"[b]\1[/b]", text)
    out = re.sub(r"`([^`]+)`", r"[code]\1[/code]", out)
    return out


def _detect_steam_appid(release_dir: Path, manifest: dict[str, Any]) -> str:
    """Auto-detect Steam AppID from manifest, README store URL, or Steam appmanifest_*.acf."""
    direct = str(manifest.get("steam_appid") or "").strip()
    if direct.isdigit():
        return direct
    for doc_name in ("README.md", "README.zh-CN.md"):
        doc_p = release_dir / "repo" / doc_name
        if doc_p.is_file():
            m = re.search(r"store\.steampowered\.com/app/(\d+)", doc_p.read_text(encoding="utf-8", errors="ignore"))
            if m:
                return m.group(1)
    tp = release_dir.parent / "TARGET_PROFILE.md"
    if tp.is_file():
        m_dir = re.search(r"Game directory:\s*`([^`]+)`", tp.read_text(encoding="utf-8", errors="ignore"))
        if m_dir:
            gdir = Path(m_dir.group(1).strip())
            if gdir.parent.name.lower() == "common" and gdir.parent.parent.name.lower() == "steamapps":
                steamapps = gdir.parent.parent
                target_folder = gdir.name.lower()
                for acf in steamapps.glob("appmanifest_*.acf"):
                    try:
                        txt = acf.read_text(encoding="utf-8", errors="ignore")
                    except OSError:
                        continue
                    m_inst = re.search(r'"installdir"\s+"([^"]+)"', txt)
                    if m_inst and m_inst.group(1).strip().lower() == target_folder:
                        m_id = re.search(r'"appid"\s+"(\d+)"', txt)
                        if m_id:
                            return m_id.group(1)
    return ""


def _extract_feature_bullets(md_path: Path, limit: int = 6) -> list[str]:
    """Extract top player-facing feature bullet lines from a README without code/tech noise."""
    if not md_path.is_file():
        return []
    lines = md_path.read_text(encoding="utf-8", errors="replace").splitlines()
    in_features = False
    bullets: list[str] = []
    for ln in lines:
        s = ln.strip()
        if s.startswith("## "):
            low = s.lower()
            if "feature" in low or "适配" in s or "特色" in s:
                in_features = True
                continue
            elif in_features:
                break
        if in_features and s.startswith("- "):
            bullets.append(s[2:].strip())
            if len(bullets) >= limit:
                break
    return bullets


def prepare_promo_bundle(
    release_dir: Path,
    *,
    owner: str | None = None,
    subreddits: list[str] | None = None,
    config_path: Path | None = None,
    force: bool = True,
) -> dict[str, Any]:
    """Generate ready-to-post Reddit, Discord, Steam Guide, and Chinese promo assets."""
    rel = release_dir.resolve()
    manifest_path = rel / "package" / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Release manifest not found: {manifest_path} (run release-init first)")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    game_name = str(manifest.get("game_name") or rel.parent.name)
    repo_name = str(manifest.get("repo_name") or f"{rel.parent.name}-vrmod")
    mod_ver = str(manifest.get("mod_version") or "1.0.0")
    tag = f"v{mod_ver}"
    platform = str(manifest.get("platform") or "Steam (PC)")
    game_ver = str(manifest.get("game_version") or "Latest")
    tested = manifest.get("tested_setup") if isinstance(manifest.get("tested_setup"), dict) else {}
    tested_str = " + ".join(
        x
        for x in (
            str(tested.get("gpu") or "").strip(),
            str(tested.get("headset") or "").strip(),
            str(tested.get("connection") or "").strip(),
        )
        if x
    ) or "NVIDIA GeForce RTX 5080 + Meta Quest 3 + Virtual Desktop"

    _, perm_owner = _read_permission_meta(rel)
    resolved_owner = (owner or perm_owner or "OWNER").strip()
    repo_url = f"https://github.com/{resolved_owner}/{repo_name}"
    release_url = f"{repo_url}/releases/tag/{tag}"
    zip_name = f"{repo_name}-{tag}.zip"

    sha_file = rel / "dist" / f"{zip_name}.sha256"
    zip_sha = ""
    if sha_file.is_file():
        parts = sha_file.read_text(encoding="utf-8", errors="replace").strip().split()
        if parts:
            zip_sha = parts[0]

    # Collect showcase screenshot raw GitHub URLs
    shots_dir = rel / "repo" / "docs" / "screenshots"
    shot_files = (
        sorted(p.name for p in shots_dir.iterdir() if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"})
        if shots_dir.is_dir()
        else []
    )
    shot_urls = [f"https://raw.githubusercontent.com/{resolved_owner}/{repo_name}/main/docs/screenshots/{fn}" for fn in shot_files]

    # Optional published YouTube showcase video (written by `vrmod.py release-media --upload-youtube`)
    yt_pub_file = rel / "media" / "youtube_published.json"
    yt_url = ""
    yt_video_id = ""
    if yt_pub_file.is_file():
        try:
            yt_pub = json.loads(yt_pub_file.read_text(encoding="utf-8-sig"))
            yt_url = str(yt_pub.get("url") or "").strip()
            yt_video_id = str(yt_pub.get("video_id") or "").strip()
        except Exception:
            pass

    en_bullets = _extract_feature_bullets(rel / "repo" / "README.md", limit=6)
    zh_bullets = _extract_feature_bullets(rel / "repo" / "README.zh-CN.md", limit=6)

    zh_patch = manifest.get("chinese_patch") if isinstance(manifest.get("chinese_patch"), dict) else {}
    has_zh_patch = bool(zh_patch.get("supported"))
    zh_patch_name = str(zh_patch.get("name") or "").strip()
    zh_patch_url = str(zh_patch.get("url") or "").strip()

    cfg = load_promo_config(config_path)
    target_subs = subreddits if subreddits else list(cfg["reddit"]["subreddits"])

    promo_dir = rel / "promo"
    promo_dir.mkdir(parents=True, exist_ok=True)

    # 1. Reddit post (English)
    reddit_title = f"[Release] {game_name} VR Mod {tag} — Free 6DoF PCVR Mod (OpenXR, Tracked Hands & One-Click Installer)"
    feat_md_en = "\n".join(f"- {b}" for b in en_bullets) if en_bullets else "- Full 6DoF stereoscopic PCVR with motion controllers & comfort options"
    shot_md_en = "\n".join(f"- Screenshot {i + 1}: {u}" for i, u in enumerate(shot_urls[:5]))
    reddit_body = (
        f"I just released **{game_name} VR Mod {tag}** — a free, open-source, unofficial 6DoF PCVR mod built for OpenXR.\n\n"
        f"**Download & Details:**\n"
        f"- GitHub Repository: {repo_url}\n"
        f"- Direct Release ({zip_name}): {release_url}\n"
        + (f"- Gameplay Showcase Video (YouTube): {yt_url}\n" if yt_url else "")
        + (f"- ZIP SHA-256: `{zip_sha}`\n" if zip_sha else "")
        + "\n**Highlights:**\n"
        f"{feat_md_en}\n\n"
        f"**Compatibility & Tested Setup:**\n"
        f"- Platform / Build: {platform} ({game_ver})\n"
        f"- Tested on: {tested_str}\n"
        f"- Install / Uninstall: Extract the zip and double-click `Install_VR_Mod.bat` (or `Uninstall_VR_Mod.bat` to cleanly restore vanilla). Does not modify original game files or save data.\n"
        + (f"\n**Screenshots:**\n{shot_md_en}\n" if shot_md_en else "")
        + "\n*Unofficial, free, non-commercial fan project. Feedback and bug reports are welcome on GitHub Issues!*"
    )

    reddit_payload = {
        "title": reddit_title,
        "text": reddit_body,
        "subreddits": target_subs,
        "flair": cfg["reddit"]["flair"],
    }

    # 2. Discord Webhook Embed JSON
    short_feats = "\n".join(f"• {b}" for b in en_bullets[:5]) if en_bullets else "• Full 6DoF PCVR with motion controllers and comfort options"
    if len(short_feats) > 1000:
        short_feats = short_feats[:997] + "..."

    fields: list[dict[str, Any]] = [
        {"name": "Platform & Build", "value": f"{platform} (`{game_ver}`)", "inline": True},
        {"name": "Version", "value": tag, "inline": True},
        {"name": "Tested Setup", "value": tested_str, "inline": False},
        {"name": "VR Highlights", "value": short_feats, "inline": False},
        {"name": "Download (One-Click Zip)", "value": f"[GitHub Release {tag}]({release_url}) | [Repository]({repo_url})", "inline": False},
    ]
    if zip_sha:
        fields.append({"name": "ZIP SHA-256", "value": f"`{zip_sha}`", "inline": False})
    if yt_url:
        fields.append({"name": "VR Gameplay Video", "value": f"[Watch on YouTube]({yt_url})", "inline": False})
    if has_zh_patch and zh_patch_url:
        fields.append({
            "name": "Chinese Patch Support (中文汉化兼容)",
            "value": f"Install [{zh_patch_name}]({zh_patch_url}) first, then install VR Mod (auto EN/ZH UI).",
            "inline": False,
        })

    embed: dict[str, Any] = {
        "title": f"{game_name} VR Mod {tag} Released (Free OpenXR PCVR)",
        "url": release_url,
        "description": (
            f"Unofficial free 6DoF PCVR mod for **{game_name}** with tracked hands, "
            f"VR-native interactions, comfort options, and one-click `Install_VR_Mod.bat` / `Uninstall_VR_Mod.bat`."
        ),
        "color": 0xE59824,
        "fields": fields,
        "footer": {"text": f"{repo_name} • Unofficial free fan mod • OpenXR"},
    }
    if shot_urls:
        embed["image"] = {"url": shot_urls[0]}

    discord_payload = {
        "username": cfg["discord"]["username"],
        "content": f"New PCVR Mod Release: **{game_name} VR Mod {tag}** — {release_url}",
        "embeds": [embed],
    }

    # 3. Copy-paste Markdown for external Flat2VR Discord (where webhooks aren't available)
    flat2vr_md = (
        f"**{game_name} VR Mod {tag} (Free OpenXR 6DoF PCVR Mod)**\n\n"
        f"{feat_md_en}\n\n"
        f"**Tested on:** {tested_str} | **Platform:** {platform} ({game_ver})\n"
        f"**Install:** Unzip & double-click `Install_VR_Mod.bat` (cleanly reversible with `Uninstall_VR_Mod.bat`).\n"
        f"**Download:** {release_url}\n"
        f"**GitHub:** {repo_url}\n"
        + (f"**Gameplay Video:** {yt_url}\n" if yt_url else "")
    )

    # 4. Bonus Steam Guide BBCode (EN) & Chinese Bilibili/Community post
    steam_yt_block = (
        f"\n[h2]VR Gameplay Video[/h2]\n[previewyoutube={yt_video_id};full][/previewyoutube]\n"
        if yt_video_id
        else (f"\n[h2]VR Gameplay Video[/h2]\n[url={yt_url}]Watch VR Gameplay Showcase on YouTube[/url]\n" if yt_url else "")
    )
    steam_zh_note = (
        f"\n[h2]Chinese Localization Patch (中文汉化兼容)[/h2]\n"
        f"Compatible with [url={zh_patch_url}]{zh_patch_name}[/url]. "
        f"Install the Chinese patch [b]first[/b], then run [b]Install_VR_Mod.bat[/b] — the VR UI automatically adapts to English or Simplified Chinese.\n"
        if has_zh_patch and zh_patch_url
        else ""
    )
    steam_bb_en = (
        f"[h1]{game_name} VR Mod {tag} — Free 6DoF PCVR Guide[/h1]\n"
        f"[i]Unofficial, free, open-source fan mod. Not affiliated with the game's developer or publisher.[/i]\n\n"
        f"[h2]Download[/h2]\n"
        f"[url={release_url}]Download {zip_name} on GitHub Releases[/url]\n"
        f"[url={repo_url}]GitHub Project Page[/url]\n"
        + (f"ZIP SHA-256: [code]{zip_sha}[/code]\n" if zip_sha else "")
        + steam_yt_block
        + f"\n[h2]VR Features[/h2]\n[list]\n"
        + "\n".join(f"[*]{_md_to_bbcode(b)}" for b in en_bullets)
        + "\n[/list]\n\n"
        f"[h2]Tested Setup[/h2]\n"
        f"{platform} ({game_ver}) — tested on [b]{tested_str}[/b]. Works with any OpenXR PCVR headset (Virtual Desktop VDXR, SteamVR, Quest Link, PSVR2, Pico, etc.).\n\n"
        f"[h2]One-Click Install & Uninstall[/h2]\n[olist]\n"
        f"[*]Extract [b]{zip_name}[/b] to any folder.\n"
        f"[*]Double-click [b]Install_VR_Mod.bat[/b] (auto-detects your Steam folder and verifies your build).\n"
        f"[*]Start your OpenXR runtime (Virtual Desktop VDXR / SteamVR / Quest Link) and launch {game_name}.\n"
        f"[*]To uninstall cleanly, double-click [b]Uninstall_VR_Mod.bat[/b].\n"
        f"[/olist]\n"
        + steam_zh_note
    )

    feat_md_zh = "\n".join(f"- {b}" for b in zh_bullets) if zh_bullets else "- 完整 6DoF 立体视野、体感双手交互与防晕优化"
    zh_patch_block = (
        f"- 兼容汉化补丁：{zh_patch_name}（{zh_patch_url}）\n"
        f"- **安装顺序**：请先安装中文汉化补丁，再运行本 VR Mod 的 `Install_VR_Mod.bat`（单包自动识别中英文界面）。\n"
        if has_zh_patch
        else ""
    )
    bilibili_zh = (
        f"# {game_name} 免费 6DoF PCVR Mod {tag} 发布（Quest 3 实测 + 一键安装）\n\n"
        f"## 推荐标题\n"
        f"- 《{game_name}》完整 6DoF VR Mod 免费发布！体感双手抓取+中英双语界面（Quest 3 + VD 实测）\n\n"
        f"## 简介 / 置顶评论\n"
        f"免费开源的非官方 PCVR Mod（OpenXR），不修改原游戏任何文件，自带双击一键安装/卸载脚本与中英文 `README.txt` / `使用说明.txt`。\n\n"
        f"**核心 VR 体验：**\n{feat_md_zh}\n\n"
        f"**支持版本与实测环境：**\n"
        f"- 平台与版本：{platform}（{game_ver}）\n"
        f"- 实测设备：{tested_str}\n"
        f"{zh_patch_block}"
        f"- GitHub 下载：{release_url}\n"
        + (f"- 压缩包 SHA-256：`{zip_sha}`\n" if zip_sha else "")
        + "\n#VR #PCVR #Quest3 #VRMod #Steam\n"
    )

    written: list[str] = []

    def save(name: str, content: str) -> None:
        target = promo_dir / name
        if target.exists() and not force:
            return
        target.write_text(content, encoding="utf-8")
        written.append(str(target))

    steam_appid = _detect_steam_appid(rel, manifest)
    steam_create_url = (
        f"https://steamcommunity.com/sharedfiles/editguide/?appid={steam_appid}"
        if steam_appid
        else "https://steamcommunity.com/ (Open game Community Hub -> Guides -> Create a Guide)"
    )
    local_media_files = sorted(
        [p for p in shots_dir.iterdir() if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}]
        if shots_dir.is_dir()
        else []
    )
    media_dir = rel / "media"
    trailer_files = sorted(media_dir.glob("*-trailer*.mp4")) if media_dir.is_dir() else []
    media_list_md = "\n".join(f"  - `{p}`" for p in (local_media_files[:5] + trailer_files[:1])) or "  - (Add screenshots/GIFs under `release/repo/docs/screenshots/`)"

    manual_guide_md = (
        f"# Manual Posting Guide — {game_name} VR Mod {tag}\n\n"
        f"> Platforms **with official APIs** (GitHub Releases, YouTube Data API v3, your own Discord Webhook) are published automatically after human approval.\n"
        f"> Platforms **without usable/safe public APIs** are listed below with exact clickable URLs, tags/flairs, media paths, and ready-to-paste copy.\n\n"
        f"## Local Media to Attach (Screenshots / GIFs / Highlight Clip)\n{media_list_md}\n\n"
        f"---\n\n"
        f"## 1. Flat2VR Official Discord (`#new-vr-mods` / `flat2vr-forum`)\n"
        f"- **URL**: https://discord.gg/flat2vr -> open **`new-vr-mods`** (or `flat2vr-forum` / `#xrshowcase`)\n"
        f"- **Recommended Tags**: `PCVR`, `Mod released` (plus engine/free tags if available)\n"
        f"- **Post Title**: `{game_name} VR Mod {tag} — Free 6DoF OpenXR PCVR Mod (Tracked Hands & One-Click Installer)`\n"
        f"- **Body**: Copy-paste `flat2vr_discord.md` and drag in 2–3 screenshots/GIFs (or trailer MP4).\n\n"
        f"## 2. Reddit (`r/flat2vr` & `r/virtualreality`)\n"
        f"- **URL #1 (Primary)**: https://www.reddit.com/r/flat2vr/submit\n"
        f"- **URL #2 (Wait 2–3 min)**: https://www.reddit.com/r/virtualreality/submit (Flair: `PCVR` / `Mod` / `Self-Promotion`)\n"
        f"- **Post Title**: `{reddit_title}`\n"
        f"- **Steps**: Attach 2–3 screenshots/GIFs (or the 30–60s trailer MP4), switch body editor to **Markdown Editor**, paste `reddit_post.md` body, and click **Post**.\n\n"
        f"## 3. Steam Community Guide (BBCode)\n"
        f"- **Direct Create URL**: {steam_create_url}\n"
        f"- **Guide Title**: `{game_name} VR Mod {tag} — Free 6DoF PCVR Mod (OpenXR & Tracked Hands)`\n"
        f"- **Category & Language**: `Modding or Configuration` + `English`\n"
        f"- **Short Summary**: `Free open-source 6DoF PCVR mod for {game_name} (OpenXR, tracked hands, physical interactions, comfort options, one-click installer).`\n"
        f"- **Section Title**: `Download, Features & Installation`\n"
        f"- **Section Body**: Paste `steam_guide_en.bbcode` verbatim (all `[h1]`/`[b]`/`[url]`/`[list]`/`[previewyoutube]` tags render automatically), upload 2–3 screenshots on the right sidebar, and click **Publish (Public)**.\n\n"
        f"## 4. Bilibili / Chinese Community (B站 / 中文社区)\n"
        f"- **Upload URL**: https://member.bilibili.com/platform/upload/video/frame\n"
        f"- **Copy & Tags**: Copy title, description, and tags from `bilibili_zh.md`"
        + (" (and chapters from `release/media/bilibili_video_notes.md`).\n" if (media_dir / "bilibili_video_notes.md").is_file() else ".\n")
    )

    save("reddit_post.json", json.dumps(reddit_payload, indent=2, ensure_ascii=False) + "\n")
    save("reddit_post.md", f"# {reddit_title}\n\n{reddit_body}\n")
    save("discord_payload.json", json.dumps(discord_payload, indent=2, ensure_ascii=False) + "\n")
    save("flat2vr_discord.md", flat2vr_md)
    save("steam_guide_en.bbcode", steam_bb_en)
    save("bilibili_zh.md", bilibili_zh)
    save("MANUAL_POST_GUIDE.md", manual_guide_md)

    return {
        "promo_dir": str(promo_dir),
        "repo_url": repo_url,
        "release_url": release_url,
        "zip_sha256": zip_sha,
        "screenshots": shot_urls,
        "subreddits": target_subs,
        "written_files": written,
    }


def post_to_reddit(
    release_dir: Path,
    *,
    confirm_human_approved: bool = False,
    dry_run: bool = False,
    subreddits_override: list[str] | None = None,
    config_path: Path | None = None,
    delay_sec: float = 2.0,
    http_post: HttpPostFn = _default_http_post,
) -> dict[str, Any]:
    """Post prepared Reddit announcement via official Reddit OAuth2 script-app API."""
    rel = release_dir.resolve()
    _require_human_approval(rel, confirm_human_approved=confirm_human_approved)

    post_file = rel / "promo" / "reddit_post.json"
    if not post_file.is_file():
        prepare_promo_bundle(rel, config_path=config_path, force=False)
    payload = json.loads(post_file.read_text(encoding="utf-8-sig"))
    title = str(payload.get("title") or "").strip()
    text = str(payload.get("text") or "").strip()
    flair = str(payload.get("flair") or "").strip()
    if not title or not text:
        raise ValueError(f"reddit_post.json missing title or text: {post_file}")

    loaded_cfg = load_promo_config(config_path)
    cfg = loaded_cfg["reddit"]
    if subreddits_override:
        subs = list(subreddits_override)
    elif loaded_cfg["config_exists"] and cfg["subreddits"]:
        subs = list(cfg["subreddits"])
    else:
        subs = list(payload.get("subreddits") or cfg["subreddits"])
    subs = [s.strip().lstrip("r/").strip() for s in subs if s.strip()]
    if not subs:
        raise ValueError("No target subreddits configured for Reddit posting.")

    if dry_run:
        return {
            "platform": "reddit",
            "dry_run": True,
            "subreddits": subs,
            "title": title,
            "text_length": len(text),
            "post_file": str(post_file),
            "credentials_ready": all(cfg[k] for k in ("client_id", "client_secret", "username", "password")),
        }

    missing = [k for k in ("client_id", "client_secret", "username", "password") if not cfg[k]]
    if missing:
        raise ValueError(
            "Missing Reddit OAuth2 credentials: "
            + ", ".join(f"VRMOD_REDDIT_{k.upper()}" for k in missing)
            + ". Create a 'script' app at https://www.reddit.com/prefs/apps and set these environment variables."
        )

    # 1. Exchange credentials for OAuth2 bearer token
    basic = base64.b64encode(f"{cfg['client_id']}:{cfg['client_secret']}".encode("utf-8")).decode("ascii")
    token_body = urllib.parse.urlencode(
        {
            "grant_type": "password",
            "username": cfg["username"],
            "password": cfg["password"],
        }
    ).encode("utf-8")
    token_headers = {
        "Authorization": f"Basic {basic}",
        "User-Agent": cfg["user_agent"],
        "Content-Type": "application/x-www-form-urlencoded",
    }
    st_tok, raw_tok = http_post("https://www.reddit.com/api/v1/access_token", token_body, token_headers, 20.0)
    if st_tok < 200 or st_tok >= 300:
        raise RuntimeError(f"Reddit OAuth token request failed (HTTP {st_tok}): {raw_tok[:300]}")
    tok_json = json.loads(raw_tok)
    access_token = str(tok_json.get("access_token") or "").strip()
    if not access_token:
        raise RuntimeError(f"Reddit OAuth returned no access_token: {raw_tok[:300]}")

    # 2. Submit self-post to each configured subreddit
    results: list[dict[str, Any]] = []
    sub_headers = {
        "Authorization": f"bearer {access_token}",
        "User-Agent": cfg["user_agent"],
        "Content-Type": "application/x-www-form-urlencoded",
    }
    for idx, sr in enumerate(subs):
        if idx > 0 and delay_sec > 0:
            time.sleep(delay_sec)
        form: dict[str, str] = {
            "api_type": "json",
            "kind": "self",
            "sr": sr,
            "title": title,
            "text": text,
            "resubmit": "true",
            "sendreplies": "true",
        }
        if flair:
            form["flair_text"] = flair
        st_sub, raw_sub = http_post(
            "https://oauth.reddit.com/api/submit",
            urllib.parse.urlencode(form).encode("utf-8"),
            sub_headers,
            20.0,
        )
        if st_sub < 200 or st_sub >= 300:
            results.append({"subreddit": sr, "ok": False, "error": f"HTTP {st_sub}: {raw_sub[:240]}"})
            continue
        parsed = json.loads(raw_sub)
        jbody = parsed.get("json") if isinstance(parsed, dict) else {}
        errs = jbody.get("errors") if isinstance(jbody, dict) else None
        if errs:
            results.append({"subreddit": sr, "ok": False, "error": str(errs)})
        else:
            data = jbody.get("data") if isinstance(jbody, dict) else {}
            results.append({
                "subreddit": sr,
                "ok": True,
                "url": str(data.get("url") or ""),
                "id": str(data.get("id") or ""),
            })

    ok_all = all(r["ok"] for r in results)
    return {
        "platform": "reddit",
        "dry_run": False,
        "ok": ok_all,
        "results": results,
    }


def post_to_discord(
    release_dir: Path,
    *,
    confirm_human_approved: bool = False,
    dry_run: bool = False,
    webhook_urls_override: list[str] | None = None,
    config_path: Path | None = None,
    http_post: HttpPostFn = _default_http_post,
) -> dict[str, Any]:
    """Post prepared Discord Rich Embed announcement via official Discord Webhook URL(s)."""
    rel = release_dir.resolve()
    _require_human_approval(rel, confirm_human_approved=confirm_human_approved)

    payload_file = rel / "promo" / "discord_payload.json"
    if not payload_file.is_file():
        prepare_promo_bundle(rel, config_path=config_path, force=False)
    payload = json.loads(payload_file.read_text(encoding="utf-8-sig"))

    cfg = load_promo_config(config_path)["discord"]
    urls = webhook_urls_override if webhook_urls_override else list(cfg["webhook_urls"])
    urls = [u.strip() for u in urls if u.strip()]

    if dry_run:
        return {
            "platform": "discord",
            "dry_run": True,
            "webhooks_masked": [mask_webhook_url(u) for u in urls],
            "payload_file": str(payload_file),
            "embed_title": (payload.get("embeds") or [{}])[0].get("title", ""),
            "credentials_ready": len(urls) > 0 and all(u.startswith(_VALID_DISCORD_PREFIXES) for u in urls),
        }

    if not urls:
        raise ValueError(
            "Missing Discord webhook URL. Set environment variable VRMOD_DISCORD_WEBHOOK_URL "
            "(or add webhook_urls in gitignored publish.local.json)."
        )

    results: list[dict[str, Any]] = []
    body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "VRModmaker/1.0",
    }
    for u in urls:
        masked = mask_webhook_url(u)
        if not u.startswith(_VALID_DISCORD_PREFIXES):
            results.append({"webhook": masked, "ok": False, "error": "URL is not an official Discord webhook endpoint"})
            continue
        sep = "&" if "?" in u else "?"
        st, raw = http_post(f"{u}{sep}wait=true", body_bytes, headers, 20.0)
        if 200 <= st < 300:
            msg_id = ""
            try:
                msg_id = str(json.loads(raw).get("id") or "")
            except Exception:
                pass
            results.append({"webhook": masked, "ok": True, "message_id": msg_id})
        else:
            results.append({"webhook": masked, "ok": False, "error": f"HTTP {st}: {raw[:240]}"})

    return {
        "platform": "discord",
        "dry_run": False,
        "ok": all(r["ok"] for r in results),
        "results": results,
    }
