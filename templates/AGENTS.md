# {{GAME_NAME}} VR Mod

Game slug: `{{GAME_SLUG}}`
Engine: `{{ENGINE}}` | Arch: `{{ARCH}}` | Graphics API: `{{GRAPHICS_API}}`
Recommended route: `{{RECOMMENDED_ROUTE}}`

All commands below assume you run from the repo root (`../..`) or pass absolute paths to `../../vrmod.py` using `../../.venv/Scripts/python.exe`.

## Before you change anything

- Read `STATUS.md`, `TARGET_PROFILE.md`, `RESEARCH.md`, `GAMEPLAY_ANALYSIS.md`, `VR_DESIGN.md`, `CONTROLS.md`, `DECISIONS.md`, and `BUGS.md` in this game folder.
- Keep work strictly inside this game directory (`mod/`, `runs/`, and the living Markdown docs). Never edit upstream files inside `../../vendor/` to work around game-specific issues.
- **Single source of truth:** these 10 files in `games/{{GAME_SLUG}}/` and `../../vrmod.py` are authoritative. Do not duplicate `vr-modding-playbook`'s 13 separate internal fleet ledger files or read skills from `../../vendor/vr-modding-with-agents/skills/`.
- **Default autonomous mode (stops before Release):** Execute **Research + Gameplay Analysis (`RESEARCH.md` + `GAMEPLAY_ANALYSIS.md`) → Pure Creative VR Design (`VR_DESIGN.md`, ignoring implementation difficulty/workload) → Independent Fresh-Context SubAgent Design Review → Technical Mapping (`CONTROLS.md`) → Implementation (T1→T3+) → Mandatory Pre-QA Design-Compliance & Code Quality Review (loops back to Engineer if any promised feature is missing/faked or code quality fails) → Independent QA Verification** end-to-end without pausing for human approval or an early mid-build headset check. Make every control/comfort/gesture decision live-configurable with a button fallback, log choices and any hook-limited fallbacks in `DECISIONS.md` (only after formal 3-attempt evidence for core features), and hand over the complete verified build + `VR_DESIGN.md` to the human for **final acceptance** (pause earlier only on hard blockers such as anti-cheat prohibition or exhausted fallbacks). **NEVER run the GitHub Release step automatically** — wait for explicit human confirmation that everything is OK before running `vrmod.py release-publish`.
- **Orchestrator & SubAgent split (Pre-QA Implementation Review + Adversarial QA Separation):** Keep the main conversation thin as the Orchestrator (owns `STATUS.md`, phase scheduling, single game-install lock, and final acceptance). Delegate work to fresh-context SubAgents across clean boundaries: `RE & Tech Researcher` + `Gameplay Analyst` → isolated `VR Experience Designer` (no RE/hook bias) → read-only `VR Experience Reviewer` → milestone-scoped `VR Mod Engineer` (builds the mod and exposes neutral env-gated GM/test primitives) → **read-only `VR Implementation & Design-Compliance Reviewer`** (audits actual `mod/` source code against `VR_DESIGN.md` & `CONTROLS.md` to block fake/stubbed/missing features AND reviews implementation code quality — loops back to Engineer until `APPROVED`) → independent adversarial `VR QA & Verifier` (runs ONLY after Implementation Review `APPROVED`; owns `scene_audit.json`, full trigger/hand-symmetry/6-DOF-decoupling/conflict test matrix, 5-category visual capture audit, and returns verdicts & evidence paths only).
- **Full-scene sweep & 100% live E2E verification:** Never rely on single-sample happy paths (e.g. right-hand-only grab, origin-only turn, or 1 proximity NPC). QA must run a full-scene `scene_audit.json` sweep (`vrmod.py verify-scene-audit`), cover **every** trigger mechanism family and **both** hands + body-zone overlap conflicts, assert rendered mesh/scrim geometry (not just internal state flags), verify VR-vs-flat gamma parity (`vrmod.py verify-gamma`), and keep all GM hooks 100% dormant when `<MOD>_TEST_SCENARIO` is unset.
- **Reading vs. lookup (English-only KB & queries):** All framework knowledge-base files (`benchmarks/*.md`, `FIRST_PRINCIPLES.md`, skills, guides) and all `vrmod.py lookup` queries MUST be **pure English** (translate non-English concepts to English before querying; player-facing mod UI and release READMEs remain bilingual where applicable). During VR experience & controls design, always read `../../.agents/skills/vr-game-design/benchmarks/FIRST_PRINCIPLES.md` (`FP-01`–`FP-10`) and `../../.agents/skills/vr-controls-design/` in full, and recall `DESIGN-###` benchmarks via `vrmod.py lookup --design "<english-mechanic>"`. For large technical corpora (`vr-modding-playbook` / `vrframework/guides/`), always route via `vrmod.py lookup` first.
- **No UI and no voice feedback:** collect playtest feedback through text notes (`runs/PLAYTEST-<stage>.md`), `BUGS.md`, and `controls.jsonl` / OpenXR traces.

## Mandatory rules

1. **Verdicts before evidence.** Run checks through `vrmod.py verify-stereo` / `verify-xr` / `verify-graphics` / `verify-gamma` / `verify-controls` / `verify-scene-audit` and read short `VERDICT` lines first. Open images or traces only when a check returns `FAIL` or `INCONCLUSIVE` — EXCEPT the 5 mandatory visual audit captures required by `verify-scene-audit`.
2. **Look, don't count — enforce real-runtime fidelity, gamma parity, & full-scene contracts.** Frame submission counters do not prove stereo, internal state flags (`held=true`) do not prove a visible non-static mesh moved to the palm, scalar distance does not prove walking direction, and origin-only turns hide pivot-arc swing. Require `VERDICT PASS` from `frame_check`, `eye_freshness`, `upright_check`, `verify-xr`, `verify-graphics --strict-real-runtime` (`SINGLETHREADED=0`, `MultithreadProtected=1`, `srgb_blit_parity`, concurrency probe), `verify-gamma <vr_eye> <flat_ref>`, `verify-controls --require-offcenter-turn` (`dot >= 0.90` across `>=90°` turns, `|cam_y - orig_cam_y| <= 0.15 m`, off-center turn shift `<= 0.08 m`), AND `verify-scene-audit --require-visual-captures`.
3. **Fail closed on build mismatch.** Pin the game binary SHA-256 in `TARGET_PROFILE.md`. Refuse to hook an unrecognized executable and log why.
4. **Nothing of the game in git.** No decompiled output, disassembly, crash dumps, or proprietary assets. `runs/` and dump extensions are gitignored.
5. **Grade every claim:** `[SPEC]`, `[SOURCE]`, `[STATIC]`, `[LIVE]`, `[HEADSET]`, `[AUTHOR]`, `[INFERENCE]`. Never promote a hypothesis without measured proof.
6. **Reproduce before fixing & keep `BUGS.md` complete.** Create a failing automated check before fixing a bug and verify it passes after; briefly log real engineering, rendering, or crash bugs found and fixed during automated bring-up & QA in `BUGS.md` (status: `fixed`) so `BUGS.md` stays a complete defect ledger before headset acceptance.
7. **3-Attempt stall circuit breaker.** After three failed hypotheses on the same bug or stage gate, stop guessing, append a Stall Report to `DECISIONS.md`, update `STATUS.md`, and ask the human.
8. **Respect anti-cheat and publisher scope.** Never attempt to bypass anti-cheat or DRM. Record publisher guidance and user scope in `RESEARCH.md`.
9. **Default locomotion = HL2-style Hybrid (Smooth Walking + Jump-Only Teleport), with strict `5648bfe` teleport safety invariants.** Use smooth stick walking for normal traversal and **Jump-Only Teleport** for jumps/gaps/ledges/platforms (with crouch-aware clearance for low spaces/vents & edge safety where applicable); **do NOT add Full/Pure Teleport locomotion mode by default** unless explicitly requested by the human owner for a game whose design permits it. Every teleport path (including Jump-Only Teleport) MUST do an upfront trigger/volume audit, validate collisions & walkability (no bare-coordinate warp), emit unconditional `S_before \ S_after` `Trigger Exit` + portal/doorway bridging (never name-allowlist `EXIT`), enforce an interaction distance guard on synthetic input hooks, sweep 100% of key progression items with squeeze-tremor jitter, and pass a continuous cross-zone state-leak regression.
10. **One run owns the game install.** Remove temporary injected DLLs/hooks after each test run, even on failure.
11. **Bilingual (English + Chinese) mod UI & localization-patch coexistence.** Whenever this game supports Chinese (either official Chinese OR a Chinese localization patch), **every newly added text element inside the VR mod** (VR menus, settings, tooltips, floating prompts, diegetic labels) MUST support **both English and Simplified Chinese** with reliable CJK font rendering and **auto-detect the active language/edition at runtime** (plus an optional `language = auto | en | zh` live config override). When a Chinese localization patch exists, the VR Mod **depends on / layers on top of the localization patch** (install order: Chinese patch first → VR Mod second) while remaining 100% compatible with the unpatched English edition in a single build.
12. **Three-State VR Camera & Comfort Law (Priority: Full 2D > 3D + Dynamic Vignette > Full 3D VR).** **State 1 (Full 3D VR, no forced vignette):** free head-look with no strong unanchored acceleration — including calm/moderate vehicles/platforms with a stable foreground visual reference (cockpit, dashboard, windshield/A-pillars, cabin, elevator cage, boat rail; optional user override only) — 100% strip `CameraShake`, headbob, and idle/breathing/seated sway. **State 2 (3D + Dynamic Vignette):** free head-look during stick locomotion or unanchored/high-accel/rough passive traversal (grappling hooks, ziplines, jump pads, free-fall/drops, slides/dashes, open-air high-speed/rough vehicles) — keep horizon level (100% strip Roll, forced pitch-to-anchor, shake, FOV warp) with continuous acceleration/angular-velocity vignette (live-adjustable/disableable) and 6-DOF hand-aim + optional Blink-Grapple (obeying collision & `S_before \ S_after` exit symmetry). **State 3 (Full 2D Cinema):** world-locked stationary flat 2D plane ONLY on genuine look-lock/forced orientation when clean 3D decoupling is unavailable, with `< 0.25 s` anti-flicker hysteresis (ignoring brief jolts & corner HUD toasts) and prompt release on control return.

## Workflow commands

```powershell
# Re-run static engine/API detection
..\..\.venv\Scripts\python.exe ..\..\vrmod.py detect "{{GAME_DIR}}"

# Unified knowledge-base lookup (English-only queries: design benchmarks/first principles, controls, playbook, vrframework guides)
..\..\.venv\Scripts\python.exe ..\..\vrmod.py lookup --principles
..\..\.venv\Scripts\python.exe ..\..\vrmod.py lookup --design "<english-mechanic-query>"
..\..\.venv\Scripts\python.exe ..\..\vrmod.py lookup --controls "<interaction-or-comfort-topic>"
..\..\.venv\Scripts\python.exe ..\..\vrmod.py lookup --symptom "<symptom>"
..\..\.venv\Scripts\python.exe ..\..\vrmod.py lookup --pattern "<ID>"
..\..\.venv\Scripts\python.exe ..\..\vrmod.py lookup --engine "<engine>" --api "<api>"
..\..\.venv\Scripts\python.exe ..\..\vrmod.py lookup --guide "<hooking-or-stereo-topic>"

# External RE toolbox (REA + Ghidra, dnSpy, AssetRipper, umodel, GDRE, MinHook, etc.)
..\..\.venv\Scripts\python.exe ..\..\vrmod.py tools --check-rea
..\..\.venv\Scripts\python.exe ..\..\vrmod.py rea inspect "<real-ntfs-exe-path>" --provider ghidra --json

# Headset-free OpenXR, graphics/gamma, locomotion, and full-scene audit verification
..\..\.venv\Scripts\python.exe ..\..\vrmod.py run-xrsim --exe "<path-to-exe>" --tape --out runs\xr-check
..\..\.venv\Scripts\python.exe ..\..\vrmod.py verify-xr runs\xr-check\xrtape\<trace>.ndjson --expect-runtime xr-sim
..\..\.venv\Scripts\python.exe ..\..\vrmod.py verify-graphics runs\xr-check\snapshots\xr_bridge.log --require-api d3d11 --strict-real-runtime
..\..\.venv\Scripts\python.exe ..\..\vrmod.py verify-gamma runs\xr-check\snapshots\vr_left.png runs\xr-check\snapshots\flat_ref.png
..\..\.venv\Scripts\python.exe ..\..\vrmod.py verify-controls runs\xr-check\snapshots\controls.jsonl --require-offcenter-turn
..\..\.venv\Scripts\python.exe ..\..\vrmod.py verify-scene-audit runs\xr-check\snapshots\scene_audit.json --e2e runs\xr-check\snapshots\e2e_results.json --require-visual-captures --require-6dof-decoupling

# Automated stereo & harness verdict checks
..\..\.venv\Scripts\python.exe ..\..\vrmod.py verify-stereo frame_check left.png right.png --reject waiting.png --ref golden_left.png
..\..\.venv\Scripts\python.exe ..\..\vrmod.py verify-stereo eye_freshness --hold h1.png h2.png --move m1.png m2.png
..\..\.venv\Scripts\python.exe ..\..\vrmod.py verify-stereo upright_check mirror.png left.png --half left

# Manual-gate GitHub Release (ONLY after explicit human confirmation!)
..\..\.venv\Scripts\python.exe ..\..\vrmod.py release-init {{GAME_SLUG}} --version 1.0.0 --owner <github-user> --find-zh-patch
..\..\.venv\Scripts\python.exe ..\..\vrmod.py release-audit {{GAME_SLUG}}
..\..\.venv\Scripts\python.exe ..\..\vrmod.py release-pack {{GAME_SLUG}}
..\..\.venv\Scripts\python.exe ..\..\vrmod.py release-publish {{GAME_SLUG}} --confirm-human-approved --dry-run
..\..\.venv\Scripts\python.exe ..\..\vrmod.py release-publish {{GAME_SLUG}} --confirm-human-approved
..\..\.venv\Scripts\python.exe ..\..\vrmod.py release-promo {{GAME_SLUG}}
```

## Available skills (in `../../.agents/skills/` and `../../.claude/skills/`)

- `vr-mod-research`: technical research pass (`PORT-00..02`), existing mods/frameworks, rendering & camera plan.
- `vr-game-design`: `GAMEPLAY_ANALYSIS.md`, pure creative `VR_DESIGN.md` (zero technical compromises, benchmarked against top VR games/mods), and mandatory independent SubAgent review.
- `vr-playbook-lookup`: targeted lookup in `vendor/vr-modding-playbook`, `vrframework`, `xr-sim`, `xr-tape`, and RE MCP tools.
- `vr-controls-design`: camera ownership, input mappings, and interaction patterns per game archetype.
- `vr-mod-test-harness`: eye checks, scripted driver, trace queries, performance A/B, and rendering compatibility gates.
- `vr-feedback-loop`: final end-to-end human acceptance handoff, text/log/trace feedback loop, bug triage, 3-attempt stall breaker, and shared guards.
- `vr-mod-game-patches`: build pinning, address tables, binary-diff porting, and live hook validation.
- `vr-mod-release`: clean packaging, audit checklist, and public-repo hygiene.
