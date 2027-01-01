# VR Experience Design Blueprint — {{GAME_NAME}} (`{{GAME_SLUG}}`)

Updated: {{DATE}}
Follow `.agents/skills/vr-game-design/SKILL.md` and read `.agents/skills/vr-controls-design/` in full before writing this document.

> **Pure VR Design Rules:**
> - **Zero technical implementation details** — no hooks, memory offsets, D3D/OpenXR calls, or class names.
> - **Do not self-censor for engineering difficulty or workload** — design the highest-quality, most fun, most immersive VR version of this game purely from the player's perspective.
> - **Be creative & VR-native** — invent custom VR UI, diegetic displays, physical wheels/holsters/tools, and spatial interactions where they elevate the experience (referencing top VR games & flagship VR mods like *Half-Life 2 VR Mod*, *Half-Life: Alyx*, *NomaiVR*, *Skyrim VR + VRIK/HIGGS/Spell Wheel*, *SubmersedVR*, *Into the Radius*, *Moss*, *Demeo*, etc.).
> - **Mandatory SubAgent review** — must be audited and `APPROVED` by a fresh-context `VR Experience Reviewer` SubAgent before technical mapping (`CONTROLS.md`) or coding begins.

## 1. VR vision & core player fantasy

- **What this game should feel like in VR**: (Paint a vivid picture of putting on the headset and playing.)
- **Core perspective & scale**: embodied first-person / third-person VR / tabletop diorama / context-switched hybrid — and why this fits `GAMEPLAY_ANALYSIS.md` best.
- **Play postures**: standing/roomscale + seated support + left-handed parity.
- **Key VR benchmark references**: (Which VR games/mods inspired specific design choices here, and why.)

## 2. Scene-by-scene VR experience transformation

Map every major phase from `GAMEPLAY_ANALYSIS.md` into how it plays and feels in VR:

### 2.1 Exploration, locomotion & traversal
- HL2-style hybrid locomotion by default (smooth stick walking + Jump-Only Teleport for jumps/gaps/ledges/vents with crouch-aware clearance & edge safety; no Full/Pure Teleport mode unless explicitly requested by the human owner), turning, physical crouch/lean, ladders/climbing/swimming/mantling.

### 2.2 Combat, weapons, tools & abilities
- Hand aiming, two-handed handling, recoil feel, reload style (manual + quick/arcade option), melee/blocking, spells/abilities, custom VR aiming/reticle behavior.

### 2.3 Item grabbing, inventory, consumables & body zones
- Physical pickup/pull, throwables, consumables, holsters/belt/over-shoulder slots, and any **custom VR-native UI** (e.g., radial weapon/item wheel like HL2VR, 3D spell/tool orb wheel, handheld backpack/pouch).

### 2.4 World interactables, puzzles, passive traversal & vehicles
- Doors, levers, buttons, terminals, physics objects, puzzles, vehicles/mounts/cockpits (stable cockpit/cabin/elevator/boat-rail foreground frames stay in State 1 Full 3D VR at calm/moderate speed without forced vignette), and passive traversal tools (grappling hooks, ziplines, jump pads: 6-DOF hand-aim + anchor highlight + haptics + button fallback, State 2 continuous dynamic vignette, optional Blink-Grapple where design permits).

### 2.5 Menus, HUD, map, dialogue & cutscenes
- How every flat HUD widget is re-imagined (diegetic wrist/weapon/body display, world-anchored markers, spatial floating panels, handheld 3D map/journal).
- Cutscenes, dialogue cameras, loading screens, and virtual-screen transitions.
- **Bilingual (English + Chinese) VR UI**: Whenever the game has official Chinese or a Chinese localization patch, every mod-added menu, setting, prompt, tooltip, and diegetic label must be designed for both English and Simplified Chinese (auto-following active game language, clean wrapping/spacing, readable CJK glyphs).

## 3. Creative VR-native additions (new UI & mechanics)

Explicitly highlight **new VR-exclusive UI or mechanics** added beyond the flat game to make the VR experience genuinely great:

| Addition | Problem solved in flat game | Player experience in VR | Reference inspiration |
| --- | --- | --- | --- |
| *(e.g., Radial VR weapon wheel)* | *(number keys / slow pause menu)* | *(flick wrist/button to spawn spatial wheel & grab weapon)* | *(Half-Life 2 VR Mod / Alyx)* |

## 4. Comfort, anti-nausea & ergonomics design

- **Three-State VR Camera & Comfort Law (`Full 2D > 3D + Dynamic Vignette > Full 3D VR`):** resolve every camera takeover & passive traversal beat in `GAMEPLAY_ANALYSIS.md`:
  - *State 1 (Full 3D VR, no forced vignette):* free head-look & calm motion (including vehicles/platforms with a stable cockpit/dashboard/cabin/lift-cage/boat-rail foreground reference), zero camera shake/headbob/idle sway.
  - *State 2 (3D + Dynamic Vignette):* free head-look during stick locomotion or unanchored/high-accel/rough passive traversal (grappling hooks, ziplines, jump pads, free-fall/drops, slides/dashes, open-air high-speed/rough vehicles) — strictly level horizon (zero Roll, forced pitch-to-anchor, shake, FOV warp) + continuous acceleration/angular-velocity vignette (live-adjustable/disableable; optional Blink-Grapple where design permits).
  - *State 3 (Full 2D Cinema):* world-locked stationary flat 2D screen ONLY when head orientation is genuinely forced/locked and clean 3D decoupling is unavailable, with `< 0.25 s` anti-flicker hysteresis and prompt release on control return.
- **Comfort-first defaults** (snap turn, live-tunable dynamic vignette, HL2-style smooth walk + Jump-Only Teleport without default Full/Pure Teleport, seated calibration).
- **Ergonomics & fatigue prevention** (avoiding gorilla-arm holds, repeatable gestures, accessible button fallback for every physical gesture).
- **Spatial audio & haptic feel** (head-tracked spatial sound, semantic haptics for grabs, holsters, impacts, weapon states).

## 5. Intentional exclusions & design trade-offs

What should **not** be forced into awkward physical gestures (and what stays fast/ergonomic on buttons) to preserve the game's core tempo:

- TBD

## 6. Ideal experience tiers (`T1`–`T4` vision)

- **T1 (Presence)**: TBD
- **T2 (Comfortable Playable VR)**: TBD
- **T3 (Signature VR Hands, Tools & Custom VR UI)**: TBD
- **T4 (Peak Immersion / Physics & Full Body)**: TBD

---

## Design Review Record (Iterative SubAgent Loop)

- **Reviewer role**: `VR Experience Reviewer` (read-only SubAgent — never edits this file)
- **Author role**: `VR Experience Designer` (evaluates every review point critically; accepts valid feedback or declines with concrete rationale, then resubmits to Reviewer until `APPROVED`, max 3 rounds)
- **Final Verdict**: `PENDING`

### Round 1
- **Reviewer Verdict**: `PENDING`
- **Reviewer Findings** (`Must-Fix` / `Creative Upgrade` / `Minor`):
  - *(Populated after SubAgent review.)*
- **Designer Response & Dispositions** (`Accepted` / `Declined + Rationale`):
  - *(Populated by original Designer SubAgent before Round 2 re-review.)*
