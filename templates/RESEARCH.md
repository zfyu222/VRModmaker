# Research — {{GAME_NAME}} (`{{GAME_SLUG}}`)

Date: {{DATE}}
Follow `vr-mod-research` and `vr-playbook-lookup`. Complete this technical research pass alongside `GAMEPLAY_ANALYSIS.md` before writing mod code. In default autonomous mode, select the highest-confidence evidence-backed route, record it in `DECISIONS.md`, and proceed directly to `VR_DESIGN.md` (with independent SubAgent review) -> `CONTROLS.md` -> implementation without pausing for human sign-off (stop only on hard blockers such as anti-cheat prohibition).

## 1. PORT-00 — Scope & intended conversion

- Exact build / store / version pinning plan: TBD
- Target headset / controllers / OpenXR runtime: TBD
- Play mode: seated / standing / roomscale (TBD)
- Completeness tier (`T0`–`T4`): TBD
- Acceptable initial stereo rung (`R1` native re-entry … `R4` reconstruction): TBD
- Explicit Phase 1 exclusions: TBD
- Publisher modding policy, anti-cheat & online play (dated sources): TBD

## 2. PORT-01 — Integration authority map

| Layer | Readable | Buildable | Modifiable | Shippable | Owner / Route |
| --- | --- | --- | --- | --- | --- |
| Engine / Renderer | TBD | TBD | TBD | TBD | `{{RECOMMENDED_ROUTE}}` |
| Game Logic / Scripts | TBD | TBD | TBD | TBD | TBD |
| Assets / UI | TBD | TBD | TBD | TBD | TBD |

## 3. Existing mods, frameworks, and prior art

Record license, last update, version compatibility, and `vrmod.py lookup --engine ... --api ...` findings:

- Existing VR mods for this exact game: TBD
- Engine-level frameworks (`UEVR` / `UUVR` / `REFramework` / `vrframework`): TBD (`{{RECOMMENDED_ROUTE}}`)
- General mod loaders / camera or FOV mods: TBD
- Localization / Chinese patch coexistence (official Chinese vs. Chinese patch):
  - Native Chinese support or Chinese patch mechanism (modified assets, `Assembly-CSharp`, `BepInEx`/translator plugin, custom CJK font): TBD
  - Compatible Chinese patch name & download URL (check author's GitHub repos first): TBD
  - Dependency & install order: **Chinese localization patch first → VR Mod layers on top** (single VR Mod build must support both English and Chinese editions automatically)
  - Runtime language/edition detection hook & CJK font fallback plan (avoid brittle English-only display-string hooks): TBD

## 4. PORT-02 — Stock baseline

- Vanilla launch command & args: TBD
- Clean restore / uninstall recipe: TBD
- Deterministic test scene & transition sequence: TBD
- Graphics API confirmed at runtime (not imports alone): `{{GRAPHICS_API}}` (pending `[LIVE]`)

## 5. Rendering, camera & frame-boundary plan

- How a frame is drawn & whether per-object matrices are CPU-premultiplied: `[UNKNOWN]`
- Existing multi-view / PiP / split-screen / mirror paths: `[UNKNOWN]`
- AA / upscaling / temporal history & vendor SDK dependencies: `[UNKNOWN]`
- Representative gameplay scenes for performance A/B: TBD

## 6. Runtime & stereo recommendation

- Runtime: OpenXR (default; justify if OpenVR is required)
- Ranked stereo approaches:
  1. Same-frame stereo (preferred if engine allows)
  2. Alternate-eye (trade-offs noted)

## 7. Gameplay contexts & integration capabilities

- Contexts (on foot, vehicle, puzzle, cursor/strategy, menu, cutscene, etc.): TBD
- Available hooks vs untested possibilities: TBD
- How requested inputs are verified against observed game outcomes: TBD

## 8. First cheap flat-screen proof experiment

Before any headset or OpenXR work, shift the candidate camera transform by a known amount on the flat screen and verify the scene shifts by the predicted fraction of screen width.

- Hypothesis: TBD
- Pass criterion: TBD
- Revert knob: TBD
