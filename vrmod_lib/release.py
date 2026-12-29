"""Manual-gate GitHub release scaffolding, player-README audit, packaging, and publishing."""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from .paths import DEFAULT_GAMES_DIR, SKILLS_DIR, TEMPLATES_DIR

RELEASE_TEMPLATES_DIR = TEMPLATES_DIR / "release"
_REPO_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}-vrmod$")
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
_PLACEHOLDER_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")
_MD_IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)#\s]+)(?:#[^)\s]+)?\)")
_MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)#\s]+)(?:#[^)\s]+)?\)")
_ZH_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")

DEFAULT_TESTED_GPU = "NVIDIA GeForce RTX 5080"
DEFAULT_TESTED_HEADSET = "Meta Quest 3"
DEFAULT_TESTED_CONNECTION = "Virtual Desktop (VD / OpenXR VDXR)"
DEFAULT_TESTED_METHOD_EN = (
    "Full real-headset PCVR playthrough (exploration, menus, core interactions, and comfort checks) "
    "plus clean one-click install and uninstall verification."
)
DEFAULT_TESTED_METHOD_ZH = (
    "使用头显进行实机 PCVR 完整游玩测试（移动探索、菜单操作、核心交互与防晕眩检查），"
    "并完整验证一键安装与一键卸载流程。"
)

# Developer/internal terms that must NOT leak into player-facing READMEs or player manuals.
_DEV_LEAK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("internal bug ID (BUG-xxx)", re.compile(r"\bBUG-\d{3}\b")),
    ("internal port gate (PORT-0x)", re.compile(r"\bPORT-0[0-2]\b")),
    ("internal workflow jargon", re.compile(r"\b(Stall Report|SubAgent|xr-sim|xr-tape|vrmod\.py)\b", re.IGNORECASE)),
    ("low-level graphics/hooking jargon", re.compile(
        r"\b(IDXGIKeyedMutex|D3D11_CREATE_DEVICE|ID3D10Multithread|HarmonyPatch|DetourAttach|MinHook|srgb_blit_parity)\b"
    )),
    ("raw memory offset/RVA", re.compile(r"\bRVA\s*[=:]|\b0x[0-9a-fA-F]{6,}\b")),
    ("internal milestone tier syntax", re.compile(r"\bT1\s*(?:->|→)\s*T2\b")),
    ("local developer path", re.compile(r"[A-Za-z]:\\(?:Users|AIProject|StaticHanHua)\\", re.IGNORECASE)),
)

_FORBIDDEN_RELEASE_EXTENSIONS = {
    ".dmp",
    ".mdmp",
    ".idb",
    ".i64",
    ".id0",
    ".id1",
    ".nam",
    ".til",
    ".gpr",
    ".asm",
    ".pak",
    ".pdb",
    ".jsonl",
    ".ndjson",
    ".log",
    ".mp4",
    ".mkv",
    ".mov",
    ".avi",
}

_LOCAL_PATH_LEAK_RE = re.compile(
    r"[A-Za-z]:\\(?:Users\\[^\\\s\"']+|AIProject\\|StaticHanHua\\)",
    re.IGNORECASE,
)
_SECRET_LEAK_RE = re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16})\b")
_HEX_BYTE_RUN_RE = re.compile(r"(?:0x[0-9a-fA-F]{2}\s*,\s*){15,}0x[0-9a-fA-F]{2}")
_CODE_EXTENSIONS = {".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".cs", ".py", ".rs", ".ps1", ".js", ".ts"}
_TEXT_SCAN_EXTENSIONS = _CODE_EXTENSIONS | {".md", ".txt", ".json", ".yml", ".yaml", ".bat", ".cmd", ".ini", ".cfg"}
_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
_ZH_PATCH_HINT_RE = re.compile(
    r"(hanhua|chinese|chs|cht|zh[-_]?cn|zh|cn|localization|localisation|translation|patch|汉化|中文|翻译)",
    re.IGNORECASE,
)


def match_chinese_patch_repo(
    repos: list[dict[str, Any]],
    game_name: str,
    slug: str,
) -> dict[str, str] | None:
    """Select the best matching Chinese localization patch repository from a list of GitHub repos."""
    raw_tokens = re.findall(r"[a-z0-9]+", f"{game_name} {slug}".lower())
    stop_words = {"the", "a", "an", "of", "and", "in", "on", "to", "vr", "mod", "vrmod"}
    game_tokens = [t for t in dict.fromkeys(raw_tokens) if len(t) >= 2 and t not in stop_words]
    if not game_tokens:
        return None

    best_score = 0
    best_repo: dict[str, str] | None = None
    for item in repos:
        rname = str(item.get("name", "")).strip()
        rurl = str(item.get("url", "")).strip()
        rdesc = str(item.get("description") or "").strip()
        if not rname or not rurl:
            continue
        rname_l = rname.lower()
        # Exclude VR mod repositories themselves
        if rname_l.endswith("-vrmod") or rname_l.endswith("-vr-mod"):
            continue
        haystack = f"{rname} {rdesc}".lower()
        matched_tokens = sum(1 for tok in game_tokens if tok in haystack)
        if matched_tokens == 0:
            continue
        has_zh_hint = bool(_ZH_PATCH_HINT_RE.search(f"{rname} {rdesc}"))
        if not has_zh_hint:
            continue
        score = matched_tokens * 10
        if slug.lower() in rname_l:
            score += 20
        if any(k in f"{rname} {rdesc}".lower() for k in ("汉化", "hanhua", "chs", "zh-cn", "chinese")):
            score += 8
        if score > best_score:
            best_score = score
            best_repo = {"name": rname, "url": rurl, "description": rdesc}
    return best_repo


def discover_chinese_patch_repo(
    game_name: str,
    slug: str,
    github_owner: str | None = None,
) -> dict[str, str] | None:
    """Query the user's own GitHub repositories via 'gh' CLI for a matching Chinese localization patch."""
    gh_exe = shutil.which("gh")
    if not gh_exe:
        return None
    owner_clean = (github_owner or "").strip()
    cmd = [gh_exe, "repo", "list"]
    if owner_clean and not owner_clean.startswith("<"):
        cmd.append(owner_clean)
    cmd.extend(["--limit", "200", "--json", "name,url,description"])
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except OSError:
        return None
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    try:
        repos = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None
    if not isinstance(repos, list):
        return None
    return match_chinese_patch_repo(repos, game_name=game_name, slug=slug)


def derive_repo_name(game_name: str, slug: str | None = None) -> str:
    """Derive canonical GitHub repository name '<english-name>-vrmod'."""
    source = game_name.strip() or (slug or "").strip()
    ascii_only = source.encode("ascii", errors="ignore").decode("ascii").lower()
    kebab = re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")
    if not kebab and slug:
        kebab = re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")
    if not kebab:
        raise ValueError(
            "Could not derive ASCII English repo name. Pass --repo-name '<game-english-name>-vrmod'."
        )
    if kebab.endswith("-vrmod"):
        repo_name = kebab
    elif kebab.endswith("-vr-mod"):
        repo_name = kebab[: -len("-vr-mod")] + "-vrmod"
    else:
        repo_name = f"{kebab}-vrmod"
    return validate_repo_name(repo_name)


def validate_repo_name(repo_name: str) -> str:
    cleaned = repo_name.strip().lower()
    if not _REPO_NAME_RE.match(cleaned):
        raise ValueError(
            f"Invalid repo name {repo_name!r}. Must follow '<english-name>-vrmod' "
            "(lowercase ASCII letters, digits, hyphens, ending with '-vrmod')."
        )
    return cleaned


def validate_version(version: str) -> str:
    cleaned = version.strip().lstrip("vV")
    if not _SEMVER_RE.match(cleaned):
        raise ValueError(f"Invalid semantic version {version!r}. Expected e.g. '1.0.0' or '0.9.0-beta.1'.")
    return cleaned


def _render_template(text: str, mapping: dict[str, str]) -> str:
    out = text
    for key, val in mapping.items():
        out = out.replace("{{" + key + "}}", val)
    return out


def _read_target_profile_hints(game_ws: Path) -> dict[str, str]:
    hints: dict[str, str] = {}
    tp = game_ws / "TARGET_PROFILE.md"
    if not tp.is_file():
        return hints
    text = tp.read_text(encoding="utf-8", errors="ignore")
    title_m = re.search(r"^#\s+Target Profile\s+[—-]\s+(.+?)\s*$", text, re.MULTILINE)
    if title_m:
        hints["game_name"] = title_m.group(1).strip()
    exe_m = re.search(r"^\s*-\s*Target executable:\s*`?([^`\r\n]+)`?\s*$", text, re.MULTILINE)
    if exe_m:
        raw_exe = exe_m.group(1).strip()
        if raw_exe and raw_exe.upper() != "TBD":
            hints["expected_exe"] = Path(raw_exe).name
    dir_m = re.search(r"^\s*-\s*Game directory:\s*`?([^`\r\n]+)`?\s*$", text, re.MULTILINE)
    if dir_m:
        raw_dir = dir_m.group(1).strip()
        if raw_dir and raw_dir.upper() != "TBD":
            hints["steam_folder_name"] = Path(raw_dir).name
    sha_m = re.search(r"^\s*-\s*SHA-256:\s*`?([0-9a-fA-F]{64})`?", text, re.MULTILINE)
    if sha_m:
        hints["expected_exe_sha256"] = sha_m.group(1).lower()
    return hints


def init_release(
    slug: str,
    version: str,
    games_root: Path = DEFAULT_GAMES_DIR,
    game_name: str | None = None,
    repo_name: str | None = None,
    github_owner: str = "<your-github-username>",
    platform: str = "Steam (PC)",
    game_version: str = "TBD (record tested game build/version)",
    official_store_url: str = "https://store.steampowered.com/",
    expected_exe: str | None = None,
    expected_exe_sha256: str | None = None,
    steam_folder_name: str | None = None,
    tested_gpu: str = DEFAULT_TESTED_GPU,
    tested_headset: str = DEFAULT_TESTED_HEADSET,
    tested_connection: str = DEFAULT_TESTED_CONNECTION,
    tested_method_en: str = DEFAULT_TESTED_METHOD_EN,
    tested_method_zh: str = DEFAULT_TESTED_METHOD_ZH,
    zh_patch_name: str | None = None,
    zh_patch_url: str | None = None,
    zh_patch_exe_sha256s: list[str] | None = None,
    auto_find_zh_patch: bool = False,
    release_dir: Path | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Scaffold games/<slug>/release/ with clean public GitHub repo + self-contained zip staging."""
    ver = validate_version(version)
    game_ws = games_root.resolve() / slug
    hints = _read_target_profile_hints(game_ws) if game_ws.is_dir() else {}

    resolved_name = (game_name or hints.get("game_name") or slug.replace("-", " ").title()).strip()
    resolved_repo = validate_repo_name(repo_name) if repo_name else derive_repo_name(resolved_name, slug)
    resolved_exe = (expected_exe or hints.get("expected_exe") or "Game.exe").strip()
    resolved_sha = (expected_exe_sha256 or hints.get("expected_exe_sha256") or "TBD").strip().lower()
    resolved_steam_folder = (steam_folder_name or hints.get("steam_folder_name") or resolved_name).strip()

    out_root = release_dir.resolve() if release_dir else (game_ws / "release")
    repo_dir = out_root / "repo"
    pkg_dir = out_root / "package"
    dist_dir = out_root / "dist"

    if out_root.exists() and not force:
        existing = [p.name for p in (repo_dir / "README.md", pkg_dir / "manifest.json") if p.exists()]
        if existing:
            raise FileExistsError(
                f"Release staging already exists at {out_root}. Pass --force to overwrite."
            )

    today = _dt.date.today()
    owner_clean = github_owner.strip() or "<your-github-username>"
    github_repo_url = f"https://github.com/{owner_clean}/{resolved_repo}"

    # Optional auto-lookup of user's own GitHub repo for a matching Chinese localization patch
    discovered_patch: dict[str, str] | None = None
    if auto_find_zh_patch and not zh_patch_url:
        discovered_patch = discover_chinese_patch_repo(resolved_name, slug, github_owner=owner_clean)
        if discovered_patch:
            zh_patch_url = discovered_patch["url"]
            if not zh_patch_name:
                zh_patch_name = discovered_patch["description"] or discovered_patch["name"]

    patch_name_clean = (zh_patch_name or "").strip()
    patch_url_clean = (zh_patch_url or "").strip()
    has_zh_patch = bool(patch_name_clean or patch_url_clean)
    compat_hashes = [
        h.strip().lower()
        for h in (zh_patch_exe_sha256s or [])
        if h.strip() and h.strip().lower() != resolved_sha
    ]

    if has_zh_patch:
        disp_name = patch_name_clean or f"{resolved_name} 汉化补丁"
        disp_url = patch_url_clean or "TBD (填写汉化补丁 GitHub 仓库或下载地址)"
        zh_patch_section = (
            f"- **兼容汉化补丁**：{disp_name}\n"
            f"- **汉化补丁下载地址**：{disp_url}\n"
            "- **安装顺序（重要）**：本 VR Mod 依赖并叠加在汉化补丁之上，**请务必先安装汉化补丁，再安装本 VR Mod**（卸载 VR Mod 时会自动保留或恢复已安装的汉化补丁）。\n"
            "- **英文原版 / 汉化版自动适配**：本 VR Mod 同时兼容英文原版与上述汉化版，启动后会自动识别玩家当前语言并切换 VR 菜单与提示，无需分别下载不同版本。"
        )
        zh_patch_note_en = (
            f"> **Using a Chinese localization patch?** This VR Mod supports both the original English game and "
            f"**{disp_name}** ({disp_url}), auto-adapting its VR interface at launch. "
            "Always install the localization patch **first**, then install this VR Mod.\n\n"
        )
    else:
        zh_patch_section = (
            "- **双语自动适配**：本 VR Mod 同时支持英文与中文环境（无论是游戏自带官方中文，还是已适配的社区汉化版），启动时自动根据当前游戏语言切换 VR 菜单与提示。\n"
            "- **如游戏无官方中文并使用汉化补丁**：请先安装对应的汉化补丁，再安装本 VR Mod（VR Mod 叠加在汉化补丁之上）。"
        )
        zh_patch_note_en = ""

    mapping = {
        "GAME_NAME": resolved_name,
        "GAME_SLUG": slug,
        "REPO_NAME": resolved_repo,
        "MOD_VERSION": ver,
        "DATE": today.isoformat(),
        "YEAR": str(today.year),
        "GITHUB_OWNER": owner_clean,
        "GITHUB_REPO_URL": github_repo_url,
        "OFFICIAL_STORE_URL": official_store_url.strip(),
        "GAME_PLATFORM": platform.strip(),
        "GAME_VERSION": game_version.strip(),
        "GAME_INTRO_EN": (
            f"*{resolved_name}* is a flat-screen PC game. Replace this paragraph with a concise, "
            "spoiler-free introduction to the original game for players."
        ),
        "GAME_INTRO_ZH": (
            f"《{resolved_name}》是一款平面 PC 游戏。请将本段替换为面向普通玩家、无剧透的原版游戏简介。"
        ),
        "TESTED_GPU": tested_gpu.strip(),
        "TESTED_HEADSET": tested_headset.strip(),
        "TESTED_CONNECTION": tested_connection.strip(),
        "TESTED_METHOD_EN": tested_method_en.strip(),
        "TESTED_METHOD_ZH": tested_method_zh.strip(),
        "ZH_PATCH_SECTION_ZH": zh_patch_section,
        "ZH_PATCH_NOTE_EN": zh_patch_note_en,
    }

    for d in (
        repo_dir / "docs" / "screenshots",
        repo_dir / ".github" / "ISSUE_TEMPLATE",
        pkg_dir / "scripts",
        pkg_dir / "payload",
        dist_dir,
    ):
        d.mkdir(parents=True, exist_ok=True)

    def copy_rendered(src_rel: str, dst: Path) -> None:
        src = RELEASE_TEMPLATES_DIR / src_rel
        if not src.is_file():
            raise FileNotFoundError(f"Missing release template: {src}")
        rendered = _render_template(src.read_text(encoding="utf-8"), mapping)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(rendered, encoding="utf-8")

    # Public GitHub repo staging tree
    copy_rendered("README.en.md", repo_dir / "README.md")
    copy_rendered("README.zh-CN.md", repo_dir / "README.zh-CN.md")
    copy_rendered("CHANGELOG.md", repo_dir / "CHANGELOG.md")
    copy_rendered("LICENSE", repo_dir / "LICENSE")
    copy_rendered("THIRD_PARTY_NOTICES.md", repo_dir / "THIRD_PARTY_NOTICES.md")
    copy_rendered("repo.gitignore", repo_dir / ".gitignore")
    (repo_dir / "docs" / "screenshots" / ".gitkeep").write_text("", encoding="utf-8")

    # Pre-filled GitHub playtest feedback form
    fb_src = SKILLS_DIR / "vr-mod-release" / "templates" / "feedback.yml"
    if fb_src.is_file():
        fb_text = fb_src.read_text(encoding="utf-8")
        fb_text = fb_text.replace("<Mod name>", f"{resolved_name} VR Mod")
        fb_text = fb_text.replace("<ZIP name example>", f"{resolved_repo}-v{ver}.zip")
        (repo_dir / ".github" / "ISSUE_TEMPLATE" / "feedback.yml").write_text(fb_text, encoding="utf-8")

    # Self-contained player zip staging tree
    copy_rendered("Install_VR_Mod.bat", pkg_dir / "Install_VR_Mod.bat")
    copy_rendered("Uninstall_VR_Mod.bat", pkg_dir / "Uninstall_VR_Mod.bat")
    copy_rendered("scripts/install.ps1", pkg_dir / "scripts" / "install.ps1")
    copy_rendered("scripts/uninstall.ps1", pkg_dir / "scripts" / "uninstall.ps1")
    copy_rendered("MANUAL_EN.md", pkg_dir / "README.txt")
    copy_rendered("MANUAL_ZH.md", pkg_dir / "使用说明.txt")
    copy_rendered("LICENSE", pkg_dir / "LICENSE")
    copy_rendered("THIRD_PARTY_NOTICES.md", pkg_dir / "THIRD_PARTY_NOTICES.txt")

    manifest = {
        "schema_version": 1,
        "game_name": resolved_name,
        "game_slug": slug,
        "repo_name": resolved_repo,
        "mod_version": ver,
        "release_date": today.isoformat(),
        "platform": platform.strip(),
        "game_version": game_version.strip(),
        "expected_exe": resolved_exe,
        "expected_exe_sha256": resolved_sha,
        "compatible_exe_sha256s": compat_hashes,
        "steam_folder_name": resolved_steam_folder,
        "chinese_patch": {
            "supported": has_zh_patch,
            "name": patch_name_clean,
            "url": patch_url_clean,
            "install_order": "install_patch_first",
        },
        "tested_setup": {
            "gpu": tested_gpu.strip(),
            "headset": tested_headset.strip(),
            "connection": tested_connection.strip(),
        },
        "preserve_paths": [],
        "owned_paths": [],
    }
    (pkg_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Manual human release permission gate file
    copy_rendered("RELEASE_PERMISSION.md", out_root / "RELEASE_PERMISSION.md")

    return {
        "release_dir": str(out_root),
        "repo_dir": str(repo_dir),
        "package_dir": str(pkg_dir),
        "dist_dir": str(dist_dir),
        "repo_name": resolved_repo,
        "mod_version": ver,
        "permission_file": str(out_root / "RELEASE_PERMISSION.md"),
        "chinese_patch": manifest["chinese_patch"],
        "discovered_zh_patch_repo": discovered_patch,
    }


def _parse_permission_file(perm_path: Path) -> dict[str, str]:
    if not perm_path.is_file():
        return {"status": "MISSING", "date": "", "checklist": "", "repo": "", "visibility": "public"}
    text = perm_path.read_text(encoding="utf-8", errors="ignore")

    def grab(label: str) -> str:
        m = re.search(rf"^\s*-\s*{re.escape(label)}\s*:\s*(.+?)\s*$", text, re.MULTILINE | re.IGNORECASE)
        return m.group(1).strip() if m else ""

    return {
        "status": grab("Status").upper() or "PENDING",
        "date": grab("Human confirmation date"),
        "note": grab("Human confirmation note"),
        "checklist": grab("Legal & compliance checklist (`checklists/before-publishing.md`) reviewed by human").lower(),
        "repo": grab("Target GitHub repo"),
        "visibility": grab("Repository visibility").lower() or "public",
    }


def _scan_player_doc_purity(doc_path: Path) -> list[str]:
    text = doc_path.read_text(encoding="utf-8", errors="ignore")
    findings: list[str] = []
    placeholders = _PLACEHOLDER_RE.findall(text)
    if placeholders:
        findings.append(f"unresolved placeholders: {', '.join(sorted(set(placeholders)))}")
    for label, pattern in _DEV_LEAK_PATTERNS:
        m = pattern.search(text)
        if m:
            findings.append(f"{label} ({m.group(0)!r})")
    return findings


def audit_release(release_dir: Path, require_permission: bool = False) -> dict[str, Any]:
    """Audit release staging (repo + package + hygiene + screenshots + human approval gate)."""
    root = release_dir.resolve()
    repo_dir = root / "repo"
    pkg_dir = root / "package"
    perm_path = root / "RELEASE_PERMISSION.md"

    checks: list[dict[str, str]] = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"name": name, "status": status, "detail": detail})

    if not root.is_dir():
        add("release_dir_exists", "FAIL", f"Release directory does not exist: {root}")
        return {"verdict": "FAIL", "exit_code": 1, "release_dir": str(root), "checks": checks}

    # 1. Manifest & repo naming convention (<english-name>-vrmod)
    manifest_path = pkg_dir / "manifest.json"
    manifest: dict[str, Any] = {}
    if not manifest_path.is_file():
        add("manifest_json", "FAIL", f"Missing {manifest_path}")
    else:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            rname = str(manifest.get("repo_name", ""))
            validate_repo_name(rname)
            mver = str(manifest.get("mod_version", ""))
            validate_version(mver)
            add("repo_name_convention", "PASS", f"{rname} (v{mver})")
        except Exception as exc:
            add("repo_name_convention", "FAIL", str(exc))

    # 2. Bilingual READMEs & cross-links
    en_readme = repo_dir / "README.md"
    zh_readme = repo_dir / "README.zh-CN.md"
    if not en_readme.is_file() or not zh_readme.is_file():
        missing = [p.name for p in (en_readme, zh_readme) if not p.is_file()]
        add("bilingual_readmes", "FAIL", f"Missing required README file(s): {', '.join(missing)}")
    else:
        en_text = en_readme.read_text(encoding="utf-8", errors="ignore")
        zh_text = zh_readme.read_text(encoding="utf-8", errors="ignore")
        link_issues: list[str] = []
        if "README.zh-CN.md" not in en_text:
            link_issues.append("README.md does not link to README.zh-CN.md")
        if "README.md" not in zh_text:
            link_issues.append("README.zh-CN.md does not link to README.md")
        if not _ZH_CHAR_RE.search(zh_text):
            link_issues.append("README.zh-CN.md contains no Chinese text")
        if link_issues:
            add("bilingual_readmes", "FAIL", "; ".join(link_issues))
        else:
            add("bilingual_readmes", "PASS", "English README.md <-> Chinese README.zh-CN.md linked")

        # 3. Required player-facing sections in both READMEs
        en_lower = en_text.lower()
        en_required = (
            ("unofficial disclaimer", ("unofficial", "not affiliated")),
            ("project overview", ("project overview", "about this mod")),
            ("about game", ("about ",)),
            ("vr features", ("vr features", "vr adaptation")),
            ("platform & version", ("platform", "version")),
            ("tested hardware/method", ("tested", "headset")),
            ("installation & uninstallation", ("install", "uninstall")),
        )
        missing_sec: list[str] = []
        for label, keywords in en_required:
            if not any(k in en_lower for k in keywords):
                missing_sec.append(f"EN:{label}")
        zh_required = (
            ("非官方声明", ("非官方",)),
            ("项目简介", ("项目简介",)),
            ("游戏介绍", ("游戏介绍",)),
            ("VR适配功能", ("vr 适配", "vr适配", "vr 功能", "vr功能")),
            ("平台与版本", ("平台", "版本")),
            ("测试设备与方法", ("测试设备", "测试方法")),
            ("安装与卸载", ("安装", "卸载")),
        )
        zh_lower = zh_text.lower()
        for label, keywords in zh_required:
            if not any(k in zh_lower for k in keywords):
                missing_sec.append(f"ZH:{label}")
        if missing_sec:
            add("readme_required_sections", "FAIL", f"Missing sections: {', '.join(missing_sec)}")
        else:
            add("readme_required_sections", "PASS", "All required EN & ZH player sections present")

        # 4. Player-facing purity (no tech/dev/bug-fixing leaks in README)
        purity_issues: list[str] = []
        for p in (en_readme, zh_readme):
            for issue in _scan_player_doc_purity(p):
                purity_issues.append(f"{p.name}: {issue}")
        if purity_issues:
            add("readme_player_purity", "FAIL", "; ".join(purity_issues))
        else:
            add("readme_player_purity", "PASS", "No technical jargon, dev bug-logs, or local paths in READMEs")

        # 5. Screenshots & GIFs embedded on homepage actually exist on disk (and GIFs <= 10 MB GitHub limit)
        img_refs: list[tuple[str, str]] = []
        broken_imgs: list[str] = []
        oversized_gifs: list[str] = []
        large_gifs: list[str] = []
        valid_imgs = 0
        for p, txt in ((en_readme, en_text), (zh_readme, zh_text)):
            for m in _MD_IMAGE_RE.finditer(txt):
                target = m.group(1)
                if target.startswith(("http://", "https://")):
                    valid_imgs += 1
                    continue
                img_refs.append((p.name, target))
                resolved = (p.parent / target).resolve()
                if not resolved.is_file() or resolved.suffix.lower() not in _IMAGE_EXTENSIONS:
                    broken_imgs.append(f"{p.name} -> {target}")
                else:
                    valid_imgs += 1
                    if resolved.suffix.lower() == ".gif":
                        sz = resolved.stat().st_size
                        mb = sz / (1024 * 1024)
                        if sz > 10 * 1024 * 1024:
                            oversized_gifs.append(f"{target} ({mb:.1f} MB > 10 MB GitHub limit)")
                        elif sz > 6 * 1024 * 1024:
                            large_gifs.append(f"{target} ({mb:.1f} MB; recommend <= 6 MB)")
        if broken_imgs:
            add("readme_screenshots", "FAIL", f"Missing or invalid screenshot/GIF(s): {', '.join(broken_imgs)}")
        elif oversized_gifs:
            add("readme_screenshots", "FAIL", f"Oversized GIF(s) exceed GitHub 10 MB limit: {', '.join(oversized_gifs)}")
        elif valid_imgs == 0:
            add("readme_screenshots", "FAIL", "No VR showcase screenshots or GIFs referenced in README.md / README.zh-CN.md")
        elif large_gifs:
            add("readme_screenshots", "WARN", f"{valid_imgs} media ref(s) verified, but large GIF(s): {', '.join(large_gifs)}")
        else:
            add("readme_screenshots", "PASS", f"{valid_imgs} verified screenshot/GIF reference(s) across READMEs")

    # 6. Player zip package structure (one-click scripts + bilingual manuals + payload)
    req_pkg_files = (
        "Install_VR_Mod.bat",
        "Uninstall_VR_Mod.bat",
        "scripts/install.ps1",
        "scripts/uninstall.ps1",
        "README.txt",
        "使用说明.txt",
        "LICENSE",
        "THIRD_PARTY_NOTICES.txt",
        "manifest.json",
    )
    missing_pkg = [rel for rel in req_pkg_files if not (pkg_dir / rel).is_file()]
    payload_dir = pkg_dir / "payload"
    payload_files = (
        [p for p in payload_dir.rglob("*") if p.is_file() and p.name != ".gitkeep"]
        if payload_dir.is_dir()
        else []
    )
    if missing_pkg:
        add("package_structure", "FAIL", f"Missing package file(s): {', '.join(missing_pkg)}")
    elif not payload_files:
        add("package_structure", "FAIL", "package/payload/ is empty — copy built mod artifacts into payload/ first")
    else:
        manual_issues: list[str] = []
        for mname in ("README.txt", "使用说明.txt"):
            mp = pkg_dir / mname
            for issue in _scan_player_doc_purity(mp):
                manual_issues.append(f"{mname}: {issue}")
        if not _ZH_CHAR_RE.search((pkg_dir / "使用说明.txt").read_text(encoding="utf-8", errors="ignore")):
            manual_issues.append("使用说明.txt contains no Chinese text")
        if manual_issues:
            add("package_structure", "FAIL", "; ".join(manual_issues))
        else:
            add(
                "package_structure",
                "PASS",
                f"One-click EN/ZH installer, uninstaller, bilingual manuals & {len(payload_files)} payload file(s) ready",
            )

    # 7. Chinese localization patch compatibility documentation check (when declared)
    zh_patch_meta = manifest.get("chinese_patch") if isinstance(manifest, dict) else None
    if isinstance(zh_patch_meta, dict) and zh_patch_meta.get("supported"):
        p_name = str(zh_patch_meta.get("name") or "").strip()
        p_url = str(zh_patch_meta.get("url") or "").strip()
        zh_doc_issues: list[str] = []
        if not p_name or p_name.upper().startswith("TBD"):
            zh_doc_issues.append("manifest chinese_patch.name is empty/TBD")
        if not p_url or not p_url.startswith(("http://", "https://")):
            zh_doc_issues.append("manifest chinese_patch.url must be a valid http(s) download URL")
        for doc_p in (zh_readme, pkg_dir / "使用说明.txt"):
            if not doc_p.is_file():
                continue
            dtxt = doc_p.read_text(encoding="utf-8", errors="ignore")
            if p_url and p_url not in dtxt:
                zh_doc_issues.append(f"{doc_p.name} missing Chinese patch download URL ({p_url})")
            if not any(k in dtxt for k in ("先安装汉化", "先装汉化", "先安装对应的汉化")):
                zh_doc_issues.append(f"{doc_p.name} missing install-order guidance (先安装汉化补丁，再安装 VR Mod)")
        if zh_doc_issues:
            add("chinese_patch_docs", "FAIL", "; ".join(zh_doc_issues))
        else:
            add("chinese_patch_docs", "PASS", f"Chinese patch ({p_name}) link & install-first order verified in ZH docs")

    # 8. GitHub issue feedback template
    fb_path = repo_dir / ".github" / "ISSUE_TEMPLATE" / "feedback.yml"
    if not fb_path.is_file():
        add("github_feedback_template", "WARN", "Missing .github/ISSUE_TEMPLATE/feedback.yml")
    else:
        fb_txt = fb_path.read_text(encoding="utf-8", errors="ignore")
        if "<Mod name>" in fb_txt or "<ZIP name example>" in fb_txt:
            add("github_feedback_template", "FAIL", "feedback.yml still contains <Mod name> or <ZIP name example> placeholders")
        else:
            add("github_feedback_template", "PASS", ".github/ISSUE_TEMPLATE/feedback.yml ready")

    # 8. Repo & package hygiene (no game dumps, local paths, secrets, or long byte runs)
    hygiene_hits: list[str] = []
    for scan_root in (repo_dir, pkg_dir):
        if not scan_root.is_dir():
            continue
        for fpath in scan_root.rglob("*"):
            if not fpath.is_file():
                continue
            rel = fpath.relative_to(root).as_posix()
            ext = fpath.suffix.lower()
            if ext in _FORBIDDEN_RELEASE_EXTENSIONS:
                hygiene_hits.append(f"forbidden file {rel}")
                continue
            if ext in _TEXT_SCAN_EXTENSIONS and fpath.stat().st_size <= 2 * 1024 * 1024:
                txt = fpath.read_text(encoding="utf-8", errors="ignore")
                if _LOCAL_PATH_LEAK_RE.search(txt):
                    hygiene_hits.append(f"local path leak in {rel}")
                if _SECRET_LEAK_RE.search(txt):
                    hygiene_hits.append(f"possible secret/token in {rel}")
                if ext in _CODE_EXTENSIONS:
                    for lineno, line in enumerate(txt.splitlines(), start=1):
                        if _HEX_BYTE_RUN_RE.search(line) and "mod-authored" not in line.lower():
                            hygiene_hits.append(f"16+ byte literal run in {rel}:{lineno}")
                            break
    if hygiene_hits:
        add("hygiene_no_leaks", "FAIL", "; ".join(hygiene_hits[:8]))
    else:
        add("hygiene_no_leaks", "PASS", "No game dumps, local paths, secrets, or raw byte runs found")

    # 9. Human release sign-off gate (manual-only!)
    perm = _parse_permission_file(perm_path)
    is_approved = (
        perm["status"] == "APPROVED"
        and bool(perm["date"])
        and perm["date"].upper() != "TBD"
        and perm["checklist"] in {"yes", "true", "done", "reviewed"}
    )
    if is_approved:
        add("human_permission_gate", "PASS", f"APPROVED on {perm['date']} ({perm['repo']})")
    elif require_permission:
        add(
            "human_permission_gate",
            "FAIL",
            f"BLOCKED: RELEASE_PERMISSION.md is {perm['status']!r} (date={perm['date']!r}, checklist={perm['checklist']!r}). "
            "Wait for explicit human confirmation before publishing!",
        )
    else:
        add(
            "human_permission_gate",
            "WARN",
            f"Status={perm['status']} (manual human approval required before release-publish)",
        )

    has_fail = any(c["status"] == "FAIL" for c in checks)
    return {
        "verdict": "FAIL" if has_fail else "PASS",
        "exit_code": 1 if has_fail else 0,
        "release_dir": str(root),
        "repo_name": manifest.get("repo_name", ""),
        "mod_version": manifest.get("mod_version", ""),
        "permission": perm,
        "checks": checks,
    }


def format_release_audit_report(report: dict[str, Any]) -> str:
    lines = [f"# Release Audit: {report['release_dir']}"]
    for c in report["checks"]:
        lines.append(f"[{c['status']:<4}] {c['name']:<26}  {c['detail']}")
    lines.append(f"VERDICT {report['verdict']}")
    return "\n".join(lines)


def pack_release(
    release_dir: Path,
    out_dir: Path | None = None,
    skip_audit: bool = False,
) -> dict[str, Any]:
    """Verify release staging and pack self-contained <repo-name>-v<version>.zip + .sha256."""
    root = release_dir.resolve()
    if not skip_audit:
        audit = audit_release(root, require_permission=False)
        if audit["verdict"] != "PASS":
            raise ValueError(
                "Release audit failed; fix all FAIL items before packing:\n"
                + format_release_audit_report(audit)
            )

    pkg_dir = root / "package"
    manifest = json.loads((pkg_dir / "manifest.json").read_text(encoding="utf-8"))
    repo_name = validate_repo_name(str(manifest["repo_name"]))
    mod_version = validate_version(str(manifest["mod_version"]))

    dist_dir = out_dir.resolve() if out_dir else (root / "dist")
    dist_dir.mkdir(parents=True, exist_ok=True)
    archive_stem = f"{repo_name}-v{mod_version}"
    zip_path = dist_dir / f"{archive_stem}.zip"
    sha_path = dist_dir / f"{archive_stem}.zip.sha256"

    file_count = 0
    with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for item in sorted(pkg_dir.rglob("*")):
            if not item.is_file():
                continue
            if "__pycache__" in item.parts or item.name == ".gitkeep" or item.suffix.lower() in {".pyc", ".pyo"}:
                continue
            rel = item.relative_to(pkg_dir).as_posix()
            zf.write(item, arcname=f"{archive_stem}/{rel}")
            file_count += 1

    sha256 = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sha_path.write_text(f"{sha256}  {zip_path.name}\n", encoding="utf-8")

    return {
        "zip_path": str(zip_path),
        "sha256_path": str(sha_path),
        "sha256": sha256,
        "file_count": file_count,
        "size_bytes": zip_path.stat().st_size,
        "repo_name": repo_name,
        "mod_version": mod_version,
    }


def _run_checked(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Command failed (rc={proc.returncode}): {' '.join(cmd)}\n"
            f"stdout: {proc.stdout.strip()}\nstderr: {proc.stderr.strip()}"
        )
    return proc


def publish_release(
    release_dir: Path,
    owner: str | None = None,
    visibility: str | None = None,
    confirm_human_approved: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Manual-gate GitHub publishing: creates/pushes squashed <name>-vrmod repo & uploads tested zip."""
    root = release_dir.resolve()
    if not confirm_human_approved:
        raise ValueError(
            "MANUAL GATE BLOCKED: Refusing to publish without --confirm-human-approved. "
            "Wait until the user explicitly confirms the VR mod has no issues and asks to publish."
        )

    audit = audit_release(root, require_permission=True)
    if audit["verdict"] != "PASS":
        raise ValueError(
            "Release audit failed (or RELEASE_PERMISSION.md is not APPROVED):\n"
            + format_release_audit_report(audit)
        )

    pkg_dir = root / "package"
    repo_dir = root / "repo"
    dist_dir = root / "dist"
    manifest = json.loads((pkg_dir / "manifest.json").read_text(encoding="utf-8"))
    repo_name = validate_repo_name(str(manifest["repo_name"]))
    mod_version = validate_version(str(manifest["mod_version"]))
    game_name = str(manifest["game_name"])

    archive_stem = f"{repo_name}-v{mod_version}"
    zip_path = dist_dir / f"{archive_stem}.zip"
    sha_path = dist_dir / f"{archive_stem}.zip.sha256"
    if not zip_path.is_file() or not sha_path.is_file():
        raise FileNotFoundError(
            f"Pre-tested release archive not found: {zip_path}. "
            "Run 'vrmod.py release-pack' and test the zip first — publish never rebuilds."
        )

    perm = audit["permission"]
    vis = (visibility or perm.get("visibility") or "public").lower()
    if vis not in {"public", "private"}:
        raise ValueError(f"Invalid visibility {vis!r}; expected 'public' or 'private'.")

    resolved_owner = (owner or "").strip()
    if not resolved_owner and "/" in perm.get("repo", ""):
        cand_owner = perm["repo"].split("/", 1)[0].strip()
        if cand_owner and not cand_owner.startswith("<"):
            resolved_owner = cand_owner
    if not resolved_owner:
        if dry_run:
            resolved_owner = "<github-owner>"
        else:
            gh_exe = shutil.which("gh")
            if not gh_exe:
                raise FileNotFoundError("GitHub CLI 'gh' not found in PATH.")
            who = _run_checked([gh_exe, "api", "user", "--jq", ".login"])
            resolved_owner = who.stdout.strip()
            if not resolved_owner:
                raise RuntimeError("Could not determine GitHub username from 'gh api user'. Pass --owner.")

    full_repo = f"{resolved_owner}/{repo_name}"
    tag = f"v{mod_version}"
    description = f"Unofficial PCVR Mod for {game_name} (OpenXR)"
    notes_file = repo_dir / "CHANGELOG.md"

    planned_steps = [
        f"Prepare fresh squashed git commit from {repo_dir} (no private dev history)",
        f"Ensure GitHub repo {full_repo} ({vis}) exists with Issues enabled and VR topics",
        f"Push branch 'main' and tag '{tag}' to https://github.com/{full_repo}.git",
        f"gh release create {tag} {zip_path.name} {sha_path.name} --repo {full_repo} --title \"{game_name} VR Mod {tag}\"",
    ]

    if dry_run:
        return {
            "dry_run": True,
            "full_repo": full_repo,
            "visibility": vis,
            "tag": tag,
            "zip_path": str(zip_path),
            "sha256_path": str(sha_path),
            "planned_steps": planned_steps,
        }

    git_exe = shutil.which("git")
    gh_exe = shutil.which("gh")
    if not git_exe or not gh_exe:
        raise FileNotFoundError("Both 'git' and GitHub CLI 'gh' must be installed in PATH to publish.")

    _run_checked([gh_exe, "auth", "status"])

    # Check if repo already exists on GitHub
    view_proc = subprocess.run(
        [gh_exe, "repo", "view", full_repo],
        capture_output=True,
        text=True,
    )
    repo_existed = view_proc.returncode == 0
    if not repo_existed:
        _run_checked(
            [
                gh_exe,
                "repo",
                "create",
                full_repo,
                f"--{vis}",
                "--description",
                description,
            ]
        )
        _run_checked(
            [
                gh_exe,
                "repo",
                "edit",
                full_repo,
                "--enable-issues",
                "--add-topic",
                "vr",
                "--add-topic",
                "vr-mod",
                "--add-topic",
                "openxr",
                "--add-topic",
                "pcvr",
            ]
        )

    # Export clean squashed commit (first release) or clean update commit (subsequent releases)
    with tempfile.TemporaryDirectory() as tmp:
        stage_git = Path(tmp) / repo_name
        remote_url = f"https://github.com/{full_repo}.git"
        if repo_existed:
            _run_checked([git_exe, "clone", remote_url, str(stage_git)])
            for existing_item in list(stage_git.iterdir()):
                if existing_item.name == ".git":
                    continue
                if existing_item.is_dir():
                    shutil.rmtree(existing_item)
                else:
                    existing_item.unlink()
            for src_item in repo_dir.iterdir():
                dst_item = stage_git / src_item.name
                if src_item.is_dir():
                    shutil.copytree(src_item, dst_item)
                else:
                    shutil.copy2(src_item, dst_item)
        else:
            shutil.copytree(repo_dir, stage_git)
            _run_checked([git_exe, "init", "-b", "main"], cwd=stage_git)
            _run_checked([git_exe, "remote", "add", "origin", remote_url], cwd=stage_git)

        _run_checked([git_exe, "add", "-A"], cwd=stage_git)
        status_out = _run_checked([git_exe, "status", "--porcelain"], cwd=stage_git).stdout.strip()
        if status_out or not repo_existed:
            _run_checked([git_exe, "commit", "-m", f"Release {game_name} VR Mod {tag}"], cwd=stage_git)
        _run_checked([git_exe, "tag", "-a", tag, "-m", f"{game_name} VR Mod {tag}"], cwd=stage_git)
        _run_checked([git_exe, "push", "-u", "origin", "main"], cwd=stage_git)
        _run_checked([git_exe, "push", "origin", tag], cwd=stage_git)

    release_cmd = [
        gh_exe,
        "release",
        "create",
        tag,
        str(zip_path),
        str(sha_path),
        "--repo",
        full_repo,
        "--title",
        f"{game_name} VR Mod {tag}",
    ]
    if notes_file.is_file():
        release_cmd.extend(["--notes-file", str(notes_file)])
    else:
        release_cmd.extend(["--generate-notes"])
    _run_checked(release_cmd)

    # Clean up any pre-release Desktop recording launcher automatically upon release
    try:
        from .media import remove_desktop_playtest_launcher

        remove_desktop_playtest_launcher(root)
    except Exception:
        pass

    return {
        "dry_run": False,
        "full_repo": full_repo,
        "repo_url": f"https://github.com/{full_repo}",
        "release_url": f"https://github.com/{full_repo}/releases/tag/{tag}",
        "visibility": vis,
        "tag": tag,
        "zip_path": str(zip_path),
        "sha256_path": str(sha_path),
    }
