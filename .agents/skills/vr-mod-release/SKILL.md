---
name: vr-mod-release
description: Package a VR mod for players, prepare bilingual player-facing GitHub docs/screenshots and one-click installer/uninstaller zips, audit repository safety, and publish to GitHub ONLY after explicit human confirmation. Use when the human confirms a finished VR mod is ready to release or asks to package/publish a mod.
---

# Releasing a VR mod (Manual-Gate GitHub Release)

> **HARD MANUAL GATE — NEVER AUTO-PUBLISH:**
> Release/publishing is **never** part of the unattended autonomous pipeline. Wait until the human has tested the mod in the headset, confirmed there are no remaining issues, and **explicitly instructed you to publish**. Before publishing, record the human's explicit approval in `games/<slug>/release/RELEASE_PERMISSION.md` (`Status: APPROVED`) and complete `checklists/before-publishing.md`. Nothing here is legal advice; publisher permission and project scope are the human's decisions.

Two jobs: a clean public GitHub repository (`<game-english-name>-vrmod`) written for ordinary players, and a self-contained player zip package with one-click install/uninstall scripts and bilingual manuals.

## VRModmaker GitHub Release Standard

### 1. Repository naming & clean export
- **Unified repository name**: `<game-english-name>-vrmod` (lowercase ASCII kebab-case English game title + `-vrmod`, e.g., `off-peak-vrmod`, `fobia-st-dinfna-hotel-vrmod`).
- **Fresh public export**: Publish from `games/<slug>/release/repo/` as a clean squashed initial commit (never push private VRModmaker dev history, logs, dumps, or reverse-engineering artifacts).
- **Issues & feedback form**: Enable GitHub Issues and ship `.github/ISSUE_TEMPLATE/feedback.yml` (adapted from [templates/feedback.yml](templates/feedback.yml) with no `<...>` placeholders left).

### 2. Player-facing bilingual README (`README.md` + `README.zh-CN.md`)
- **English by default** in `README.md`, with a prominent top-of-page language switcher linking to Simplified Chinese **`README.zh-CN.md`** (and `README.zh-CN.md` linking back to `README.md`).
- **Audience = ordinary players ONLY**:
  - **NO technical implementation details** (no hooking internals, D3D11/KeyedMutex/Harmony/BepInEx plumbing, shader/gamma math, memory addresses/RVAs, or `xr-sim`/`xr-tape` test harness talk).
  - **NO development process or bug-hunting diary** (do not mention internal bug IDs like `BUG-001`, milestone tiers like `T1/T2/T3`, or "we hit problem X and fixed it by Y").
  - Keep technical and design documentation in separate docs (e.g., sanitized `docs/` files if desired), never cluttering the homepage README.
- **Required sections in both `README.md` and `README.zh-CN.md`**:
  1. **Unofficial disclaimer** ("Unofficial, free, non-commercial, not affiliated") + link to the official game store page.
  2. **Project Overview (项目简介)**: Concise, player-friendly summary of what the VR mod adds.
  3. **About the Game (游戏介绍)**: Brief, spoiler-free introduction to the original flat-screen game.
  4. **VR Showcase Screenshots (VR 实机截图展示)**: Embed **3–5 clean in-VR screenshots** from `docs/screenshots/` right on the homepage README showing real VR-adapted features (e.g., VR hands/props, world interaction, VR-adapted menus/UI, iconic scale/view). Strip debug overlays, FPS counters, and dev text before capturing; verify compliance with publisher fan-content guidelines.
  5. **VR Adaptation Features (VR 适配性功能)**: Plain-language list of player-visible VR capabilities (6DoF stereo vision, motion-controller interactions, VR menus/UI, comfort options) plus a compact Quick Controls table.
  6. **Supported Platform & Game Version (适配的游戏平台与版本号)**: Store platform (Steam / GOG / Epic), exact tested game version/build, and plain-language note on safe version checks when the game updates.
  7. **Tested Hardware & Method (测试设备与测试方法)**: Record real tested hardware & method — author default baseline is **`NVIDIA GeForce RTX 5080 + Meta Quest 3 + Virtual Desktop (VD / OpenXR)`** with full real-headset playthrough and clean install/uninstall verification. Note untested headsets transparently.
  8. **Chinese Localization Patch Compatibility & Install Order (汉化补丁兼容与安装顺序 — in `README.zh-CN.md` & `使用说明.txt`)**:
     - If the original game lacks official Chinese and the VR Mod is compatible with a Chinese localization patch, explicitly state the **compatible patch name**, its **download URL** (always search the author's own GitHub repositories first via `vrmod.py release-init ... --find-zh-patch` or `gh repo list <owner>` and link that GitHub repo URL whenever found!), and the required **install order: install the Chinese localization patch FIRST, then install the VR Mod** (VR Mod layers on top of the localization patch, not vice versa; uninstalling the VR Mod restores pre-existing patch files cleanly).
     - Also note that a single VR Mod build **automatically adapts to both English and Chinese** (whether official Chinese or Chinese-patched), including all mod-added VR menus and prompts.
     - If the Chinese patch modifies the game EXE, record its digest in `manifest.json`'s `compatible_exe_sha256s` (`--zh-patch-exe-sha256`) so `Install_VR_Mod.bat` accepts both vanilla English and Chinese-patched EXEs cleanly.
  9. **Installation & Uninstallation (安装与卸载方法)**: Simple steps pointing to the one-click `Install_VR_Mod.bat` and `Uninstall_VR_Mod.bat` scripts inside the zip (highlighting "install Chinese patch first" when applicable), how to launch in VR, save-file safety, and a friendly note about Windows SmartScreen / antivirus false positives on unsigned community mods.
  10. **FAQ, License & Credits**: Common player questions, feedback link, `LICENSE`, and `THIRD_PARTY_NOTICES.md`.

### 3. Self-contained player zip (`<game-english-name>-vrmod-v<version>.zip`)
Players extract one zip and immediately see clean, obvious entry points at the archive root:

```text
<game-english-name>-vrmod-v<version>/
├── Install_VR_Mod.bat          # Double-click one-click installer (EN/ZH)
├── Uninstall_VR_Mod.bat        # Double-click one-click uninstaller (EN/ZH)
├── README.txt                  # English player install & usage manual (matches README.md)
├── 使用说明.txt                # Chinese player install & usage manual (中文安装与使用说明，与 README.zh-CN.md 一致)
├── LICENSE
├── THIRD_PARTY_NOTICES.txt
├── manifest.json               # Mod version, supported game build/SHA-256, preserve/owned paths
├── scripts/
│   ├── install.ps1             # Auto-detects Steam/custom folder, checks SHA-256, preserves configs, writes receipt
│   └── uninstall.ps1           # Removes ONLY mod-owned files (path-escape guarded), restores backups, verifies vanilla EXE
└── payload/                    # Mod binaries/plugins/configs copied into game directory
```

Always ship a companion `.sha256` checksum file alongside the zip on GitHub Releases.

### 4. Standard CLI workflow (`vrmod.py`)
```powershell
# 1. Scaffold clean release staging under games/<slug>/release/ (Permission starts as PENDING)
#    Use --find-zh-patch to auto-search the owner's GitHub repos for a matching Chinese localization patch,
#    or pass --zh-patch-name / --zh-patch-url / --zh-patch-exe-sha256 explicitly.
.venv\Scripts\python.exe vrmod.py release-init <slug> --version 1.0.0 --owner <github-user> --platform "Steam (PC)" --game-version "<tested-build>" --find-zh-patch

# 2. Populate games/<slug>/release/:
#    - Copy clean player-profile mod files into package/payload/
#    - Add 3-5 clean VR feature screenshots into repo/docs/screenshots/
#    - Customize player-facing README.md, README.zh-CN.md, README.txt, 使用说明.txt, CHANGELOG.md, THIRD_PARTY_NOTICES
#    - Set preserve_paths / owned_paths in package/manifest.json

# 3. Run automated release audit (checks <name>-vrmod, EN+ZH README cross-links, player purity,
#    screenshot existence, one-click scripts, bilingual manuals, and zero game-data/path/secret leaks)
.venv\Scripts\python.exe vrmod.py release-audit <slug>

# 4. Pack <game-english-name>-vrmod-v<version>.zip + .sha256
.venv\Scripts\python.exe vrmod.py release-pack <slug>

# 5. Test the exact built zip cleanly: unzip -> Install_VR_Mod.bat -> play -> Uninstall_VR_Mod.bat

# 6. ONLY AFTER explicit human confirmation:
#    Update games/<slug>/release/RELEASE_PERMISSION.md (Status: APPROVED, date, checklist: yes)
#    Preview first with --dry-run, then publish to GitHub:
.venv\Scripts\python.exe vrmod.py release-publish <slug> --confirm-human-approved --dry-run
.venv\Scripts\python.exe vrmod.py release-publish <slug> --confirm-human-approved

# 7. Optional social announcement (Reddit OAuth2 + Discord Webhooks + ready-to-paste Flat2VR/Steam/Bilibili copy):
#    Configure env vars (VRMOD_REDDIT_CLIENT_ID/SECRET/USERNAME/PASSWORD, VRMOD_DISCORD_WEBHOOK_URL)
#    and optional gitignored publish.local.json (copy from publish.example.json).
.venv\Scripts\python.exe vrmod.py release-promo --check-config
.venv\Scripts\python.exe vrmod.py release-promo <slug>
.venv\Scripts\python.exe vrmod.py release-promo <slug> --post-all --confirm-human-approved --dry-run
.venv\Scripts\python.exe vrmod.py release-promo <slug> --post-all --confirm-human-approved
```

### 5. Optional Social Announcement Bundle (`release-promo`, Manual-Gate Only)
- `vrmod.py release-promo <slug>` generates 6 ready-to-use promo assets under `games/<slug>/release/promo/`:
  `reddit_post.json`, `reddit_post.md`, `discord_payload.json`, `flat2vr_discord.md`, `steam_guide_en.bbcode`, and `bilibili_zh.md`.
- Live posting (`--post-reddit`, `--post-discord`, `--post-all`) enforces the exact same fail-closed manual gate as `release-publish` (`RELEASE_PERMISSION.md` = `APPROVED` + `--confirm-human-approved`).
- Store secrets ONLY in Windows environment variables (`VRMOD_REDDIT_*`, `VRMOD_DISCORD_WEBHOOK_URL`) or gitignored `publish.local.json` (never commit tokens or webhook URLs).

---

## Nothing of the game's leaves your machine

A hooking mod accumulates game material without anyone deciding to ship it. Before a repo goes
public, find and remove:

- **Decompiler and disassembler output** (`*.c` from Ghidra, `*.asm` listings), crash minidumps
  of the game process, and game data files used as test fixtures. Tests that need game data
  read it from the player's own install at test time and skip when it isn't there.
- **Game code as byte literals.** Prologue checks, call-site patterns, build tables and
  "expected bytes" arrays are copies of the game's code. Replace each with a digest: the
  reference RVA, the length and the SHA-256 of the bytes there, hashed against the running
  build's bytes at run time (`vr-mod-game-patches` has the table layout). A ported build's table
  holds only offsets and the XOR delta of the bytes that moved, never the bytes. Signatures for
  finding addresses after the next patch are game bytes too: generate them into an ignored
  folder for an offline scan script, not into the repo or the DLL.
- **Automated leak checks.** Run `vrmod.py release-audit <slug>`, which scans tracked sources
  and package files for 16+ byte literal runs (unless marked `mod-authored`), forbidden dump/RE
  extensions, local machine paths/usernames, and secrets. Check the shipped DLL as well when
  applicable.
- **History.** All private development artifacts remain in your private workspace history.
  `vrmod.py release-publish` exports a fresh squashed commit from `release/repo/` so private
  history never reaches GitHub.
- **Dev tools count too.** Diagnostic scripts in the public tree are published even if the
  package doesn't ship them. Keep dev/RE scripts out of `release/repo/`.
- **Licences.** Ship your own `LICENSE` plus `THIRD_PARTY_NOTICES.md` / `THIRD_PARTY_NOTICES.txt`
  covering every bundled component (OpenXR loader, mod loaders like BepInEx, Harmony, MinHook, etc.).

## Packaging & installer quality rules

- **Build derived data on the player's machine.** Never redistribute repacked game assets or paks;
  if derived data is needed, build it on the player's machine after verifying input hashes.
- **Pin the game build (fail closed).** `manifest.json` pins `expected_exe` and `expected_exe_sha256`.
  `scripts/install.ps1` refuses an unknown build cleanly with a bilingual explanation instead of
  silently breaking the game.
- **Zero hardcoded developer paths.** Never ship `D:\Program Files...` or `..\..\runs\deps` in
  player install scripts. Auto-detect Steam libraries via registry + `libraryfolders.vdf`, check
  extraction folder, or prompt the player to drag-and-drop their game folder.
- **Owned-files receipt & safe uninstall.** `scripts/install.ps1` records every installed file in
  `.vrmod_installed_files.json` and backs up any replaced vanilla file in `.vrmod_backup/`.
  `scripts/uninstall.ps1` enforces a path-containment guard (refuses any path escaping the game
  folder), removes ONLY mod-owned files, restores backups, and never touches player saves.
- **Preserve player settings across updates.** List user VR config files in `manifest.json`
  `preserve_paths` so reinstalling or upgrading never wipes player calibrations or comfort settings.
- **Strip dev costs from the player build.** Debug overlays, test/GM scenarios (`<MOD>_TEST_SCENARIO`),
  verbose per-frame trace dumps, and diagnostic sliders must be OFF/dormant by default in the
  shipped player payload.
- **Ship what you tested.** `release-publish` uploads the exact `.zip` and `.sha256` built by
  `release-pack` and tested on disk — never rebuild inside the publish command.
- **Windows PowerShell 5.1 compatibility:** Judge native tools (`git`, `gh`, compilers) by exit
  code and keep player `.ps1` scripts compatible with stock Windows PowerShell 5.1 (no PS 7-only
  syntax).

## Rendering gates

For the first release, and every one that changes rendering, performance, compatibility or defaults:

- **Compatibility:** the harness's
  [checks](../vr-mod-test-harness/references/rendering-compatibility.md) are complete for the
  GPU/AA/runtime combinations you advertise. Claim only what was tested on real hardware; list
  untested hardware transparently.
- **Performance:** every workaround in `STATUS.md` has been through the harness's
  [performance procedure](../vr-mod-test-harness/references/performance.md).
- **The package matches the evidence.** Record the zip SHA-256 and confirm the packaged defaults
  match the tested build (diagnostics off, GM hooks dormant).

## Final pre-publish checklist (before `release-publish`)

- [ ] Human has completed headset acceptance and **explicitly approved publishing** (`RELEASE_PERMISSION.md` = `APPROVED`).
- [ ] `checklists/before-publishing.md` reviewed by the human.
- [ ] Clean end-to-end test from the built `.zip`: extract → `Install_VR_Mod.bat` → launch & verify in VR → `Uninstall_VR_Mod.bat` → clean vanilla game confirmed.
- [ ] `README.md` (English) and `README.zh-CN.md` (Chinese) cross-linked, player-only (zero tech/dev clutter), with 3–5 clean VR feature screenshots under `docs/screenshots/`.
- [ ] `README.txt` (English) and `使用说明.txt` (Chinese) inside the zip match the README content accurately and include clear install/uninstall steps.
- [ ] `vrmod.py release-audit <slug> --require-permission` returns `VERDICT PASS`.
- [ ] `vrmod.py release-publish <slug> --confirm-human-approved --dry-run` verified before live push.
