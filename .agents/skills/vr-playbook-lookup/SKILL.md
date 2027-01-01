---
name: vr-playbook-lookup
description: Query the vendored vr-modding-playbook knowledge base, reference C++ VR math, vrframework scaffold, and headset-free OpenXR tools (xr-sim and xr-tape) without reading huge chapters end-to-end. Use when investigating rendering faults, stereo alignment errors, camera/projection math, hook safety, RE workflow, engine prior art, or running headset-free OpenXR checks.
---

# VR playbook lookup & OpenXR toolchain

Never read 100–350 KB playbook chapters end-to-end. Route by symptom, pattern ID, or engine/API using `vrmod.py lookup`, read only the matched section, and tag every claim with its evidence grade.

> **Standing Rule — English-Only Knowledge Base & Lookup:** All framework knowledge-base files (`benchmarks/*.md`, `FIRST_PRINCIPLES.md`, skills, guides) and all `vrmod.py lookup` queries MUST be **pure English**. Always translate non-English concepts into English keywords/phrases before calling `vrmod.py lookup` (player-facing mod UI and release READMEs remain bilingual EN + ZH where applicable).

## Quick lookup commands

Run from the repository root (`D:\AIProject\VRModmaker`):

```powershell
# Tier-0 always-read VR Design First Principles (FP-01..FP-09) & Tier-1 English-only design benchmarks (DESIGN-###)
.venv\Scripts\python.exe vrmod.py lookup --principles
.venv\Scripts\python.exe vrmod.py lookup --design "grapple"
.venv\Scripts\python.exe vrmod.py lookup --design "sniper scope"

# Quick recall during coding/debugging (NOT for initial controls design — read vr-controls-design in full when designing)
.venv\Scripts\python.exe vrmod.py lookup --controls "takeover"

# Symptom -> failure-atlas.md (FAIL-*) and symptom-index.md
.venv\Scripts\python.exe vrmod.py lookup --symptom "canted"

# Recipe ID or keyword -> pattern-catalog.md (CAM-*, STR-*, etc.)
.venv\Scripts\python.exe vrmod.py lookup --pattern "CAM-001"

# Engine / graphics API prior art -> vendor/vr-modding-playbook/tools/prior_art.py
.venv\Scripts\python.exe vrmod.py lookup --engine unreal --api d3d11

# Custom-engine C++ hooking & architecture guide -> vendor/vrframework/guides/
.venv\Scripts\python.exe vrmod.py lookup --guide "stereo"
```

**Source-of-truth precedence:** Use `games/<slug>/` (10 living docs, including `GAMEPLAY_ANALYSIS.md` and `VR_DESIGN.md`) and `.agents/skills/` as authoritative; do not recreate `vr-modding-playbook`'s 13 internal fleet ledger files or read skills from `vendor/vr-modding-with-agents/skills/`. During VR experience design (`vr-game-design`), always read `.agents/skills/vr-game-design/benchmarks/FIRST_PRINCIPLES.md` (`FP-01`–`FP-09`, ~6 KB) and `.agents/skills/vr-controls-design/` (~59 KB) in full, recall `DESIGN-###` precedents via English-only `vrmod.py lookup --design`, and run an independent SubAgent review; use `vrmod.py lookup` to route large technical corpora (`vr-modding-playbook` ~2.7 MB and `vrframework/guides/` ~429 KB).

Each lookup caps matches so context stays small. Open only the specific line range referenced in the output.

## Unified Knowledge Base Routing Table (6 English-Only Entry Points)

| Retrieval Flag / Entry | Target Corpus | Primary Use |
| --- | --- | --- |
| `--design "<q>"` & `--principles` | `.agents/skills/vr-game-design/benchmarks/` (`FIRST_PRINCIPLES.md` Tier-0 `FP-01`–`FP-09` + `DESIGN-001`–`DESIGN-023` English-only cards) | Creative VR design recall, classic VR game/mod benchmarks, and novel-mechanic derivation (English keywords only) |
| `--controls "<q>"` *(read full during design)* | `.agents/skills/vr-controls-design/` (~59 KB, 14 files) | Archetype camera/input rules, body zones, takeovers, comfort defaults |
| `--symptom "<q>"` | `vendor/vr-modding-playbook/docs/failure-atlas.md` (`FAIL-*`) & `docs/symptom-index.md` | Symptom -> cheap discriminating test -> root cause |
| `--pattern "<q>"` | `vendor/vr-modding-playbook/docs/pattern-catalog.md` (`CAM-*`, `STR-*`, etc.) | Reusable technical implementation recipes with stable IDs |
| `--engine "<e>" --api "<a>"` | `vendor/vr-modding-playbook/tools/prior_art.py` (`sources.yml`) | Engine & graphics API prior art and framework selection |
| `--guide "<q>"` | `vendor/vrframework/guides/` (~429 KB) | Custom/proprietary engine C++ hooking & `IEngineAdapter` architecture |

## Direct playbook & reference paths

| Need | Where to look |
| --- | --- |
| New or blocked port classification (`PORT-00..13`) | `vendor/vr-modding-playbook/docs/start-new-port.md` |
| Symptom -> cheap discriminating test -> root cause | `vendor/vr-modding-playbook/docs/failure-atlas.md` (`FAIL-...`) and `docs/symptom-index.md` |
| Reusable implementation recipe with stable ID | `vendor/vr-modding-playbook/docs/pattern-catalog.md` (`CAM-...`, `STR-...`, etc.) |
| Unreal Engine target with UEVR | `vendor/vr-modding-playbook/docs/uevr-route.md` |
| Custom or proprietary engine C++ scaffold | `vendor/vrframework/README.md`, `vendor/vrframework/include/` (`IEngineAdapter`), and `guides/00-README.md` |
| Tested C++ rotation, pose, projection, hook-safety math | `vendor/vr-modding-playbook/reference/include/vrref/` (`a1_rotation.h`..`a5_capture.h`, `vrmath.h`) |
| Binary RE discipline (Ghidra, Cheat Engine, ReGenny, Frida, RenderDoc, apitrace) | `vendor/vr-modding-playbook/AGENT_RE_WORKFLOW.md` |
| First stereo image refuses to fuse | `vendor/vr-modding-playbook/docs/09-d3d11-openxr-injection.md` (5-minute differential diagnosis) |
| Legacy graphics APIs (D3D7/8/9, legacy GL) | `vendor/vr-modding-playbook/docs/10-graphics-apis.md` (and optional `apitrace-mcp`) |

## Headset-free OpenXR verification (`xr-sim` + `xr-tape`)

Test OpenXR submissions deterministically without wearing a headset or touching the machine-wide OpenXR registry:

```powershell
# Run an OpenXR exe under xr-sim with xr-tape attached and auto-check the wire trace
.venv\Scripts\python.exe vrmod.py run-xrsim --exe C:\path\to\app.exe --tape --out games\<slug>\runs\xr-check

# Re-check an existing xr-tape trace
.venv\Scripts\python.exe vrmod.py verify-xr games\<slug>\runs\xr-check\xrtape\<trace>.ndjson --expect-runtime xr-sim
```

`run-xrsim --tape` enforces three silent-failure guards:
1. Refuses elevated shells (OpenXR loader ignores `XR_API_LAYER_PATH` / `XR_ENABLE_API_LAYERS` when elevated).
2. Verifies PE architecture match between the target executable and `xrtape_layer.dll`.
3. Requires a newly written `.ndjson` trace with a valid `{"r":"header",...}` first line.

Known limits:
- `xr-tape` observes OpenXR (Khronos loader), not OpenVR (`IVRCompositor::Submit`).
- Wire checks verify geometry/contract/timing, not visual feel or comfort. Always combine with `vr-mod-test-harness` image checks and an early human headset look.

## Local RE toolbox & REA + Ghidra MCP

Reuse the configured external reverse-engineering toolbox (`tools.json` -> `D:\StaticHanHua\Tools`, zero binary duplication). See [re-toolbox.md](references/re-toolbox.md) for the full engine-to-tool mapping (`dnSpy`, `AssetRipper-CLI`, `UABEA`, `BepInEx`, `umodel`, `repak`, `UnrealAssetProbe`, `GDRETools`, `MinHook`, `QuickBMS`, `xdelta3`, `HDiffPatch`).

```powershell
# List all configured RE tools (add --check-rea to run REA Ghidra health check)
.venv\Scripts\python.exe vrmod.py tools --check-rea

# Run REA + Ghidra CLI (enforces real local NTFS path guard; rejects UNC/junctions/symlinks)
.venv\Scripts\python.exe vrmod.py rea inspect "D:\real\game\Game.exe" --provider ghidra --json
```

Workspace MCP configs (`.mcp.json` and `.codex/config.toml`) register `rea` backed by local Ghidra 12.1.4 + JDK 21:
- **rea MCP (Ghidra)**: `open_binary` (`provider_id: "ghidra"`) -> `search_strings` -> `xrefs` -> `resolve_containing_procedure` -> `procedure_pseudo_code` -> `close_binary`. Confirm against the shipping binary; never treat an SDK header as proof of retail layout.
- **Optional external MCPs** (when installed in your session): `renderdoc-mcp` (`.rdc` D3D11/D3D12/Vulkan/GL captures) and `apitrace-mcp` (DirectDraw/D3D7–9 and legacy OpenGL matrix/FOV extraction).

## Evidence grading vocabulary

Tag every technical claim in `TARGET_PROFILE.md`, `RESEARCH.md`, `DECISIONS.md`, and `BUGS.md`:

| Tag | Meaning |
| --- | --- |
| `[SPEC]` | Guaranteed by an API specification or platform documentation |
| `[SOURCE]` | Read directly in owned or upstream source code |
| `[STATIC]` | Established by static binary / PE / disassembly analysis |
| `[LIVE]` | Observed in a running target process |
| `[HEADSET]` | Accepted visually or behaviorally in a physical headset |
| `[AUTHOR]` | Claimed by an external author, not independently verified here |
| `[INFERENCE]` | Transferable hypothesis still unproven on this target |

Never promote `[INFERENCE]` or `[STATIC]` to `[LIVE]` or `[HEADSET]` without fresh measured proof. Preserve negative and ambiguous results with dates and exact evidence paths.
