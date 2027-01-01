# VR Experience Design Blueprint — {{GAME_NAME}} (`{{GAME_SLUG}}`)

Updated: {{DATE}}
Follow `.agents/skills/vr-game-design/SKILL.md`: read `.agents/skills/vr-controls-design/` (~59 KB) and Tier-0 `.agents/skills/vr-game-design/benchmarks/FIRST_PRINCIPLES.md` (`FP-01`–`FP-10`, open-evolving, <8 KB) in full, then query `.agents/skills/vr-game-design/benchmarks/INDEX.md` + English-only `vrmod.py lookup --design "<english-mechanic>"` for every core mechanic family before writing this document.

> **Pure VR Design Rules:**
> - **Zero technical implementation details** — no hooks, memory offsets, D3D/OpenXR calls, or class names.
> - **Do not self-censor for engineering difficulty or workload** — design the highest-quality, most fun, most immersive VR version of this game purely from the player's perspective.
> - **Be creative & VR-native** — invent custom VR UI, diegetic displays, physical wheels/holsters/tools, and spatial interactions where they elevate the experience, citing matched `DESIGN-###` benchmarks (or deliberate deviations) and applying `FP-01`–`FP-10` (open-evolving) to any novel/unprecedented mechanics.
> - **Mandatory SubAgent review** — must be audited and `APPROVED` by a fresh-context `VR Experience Reviewer` SubAgent before technical mapping (`CONTROLS.md`) or coding begins.

## 1. VR vision & core player fantasy

- **What this game should feel like in VR**: (Paint a vivid picture of putting on the headset and playing.)
- **Core perspective & scale**: embodied first-person / third-person VR / tabletop diorama / context-switched hybrid — and why this fits `GAMEPLAY_ANALYSIS.md` best.
- **Play postures**: standing/roomscale + seated support + left-handed parity.
- **Recalled `DESIGN-###` benchmark citations & deviations**: (List every core mechanic family queried via `vrmod.py lookup --design`, the cited `DESIGN-###` card(s) and reference games/mods, plus rationale for any deliberate deviation.)

| Mechanic Family | Cited `DESIGN-###` Card(s) | Applied Pattern or Deliberate Deviation |
| --- | --- | --- |
| *(e.g., On-foot traversal / gaps)* | *(`DESIGN-001`)* | *(HL2 hybrid smooth walk + Jump-Only Teleport; no default Full Teleport)* |

### First-Principles Check (`FP-01`+) & Novel-Mechanic Derivations

Verify the blueprint against the open, evolvable axes in `.agents/skills/vr-game-design/benchmarks/FIRST_PRINCIPLES.md`, and for any **novel/unprecedented mechanic** with no `DESIGN-###` precedent, document its `FP-08` variable-to-mode derivation across all active axes (and note any newly discovered dimension that warrants adding/refining an `FP-##` axis):

- [ ] `FP-01` Camera & Vestibular Comfort (`Head Orientation × Foreground Anchor × Passive Accel/Jump` -> 3-State / Stand-Beside 3D)
- [ ] `FP-02` Optical, Scale & Embodiment Hygiene (stereo depth, PiP optics vs FOV zoom, 1:1 or diorama scale, near-clip clearance)
- [ ] `FP-03` Spatial Information & UI Placement (`Glance Frequency × Info Density` -> Diegetic / Wrist / Handheld / World-Space Panel)
- [ ] `FP-04` Sensorimotor Channel Decoupling (`Head = Look`, `6-DOF Hands = Aim/Ray`, `Stick = Move`; zero neck-as-mouse)
- [ ] `FP-05` Interaction Physicality & Visible-Prop Gate (`Freq × Crisis × Fatigue × Real Visible 3D Prop?`; no invisible-prop miming + button fallback)
- [ ] `FP-06` Locomotion & World-Invariant Conservation (HL2 hybrid default; collision + `S_before \ S_after` trigger symmetry + native button ownership)
- [ ] `FP-07` Multimodal Feedback & Non-Forced Attention Guidance (Visual + `15–25 ms` Haptics + Spatial Audio + non-forced 360° sightline/audio cues)
- [ ] `FP-08` Novel-Mechanic Derivation & Axis Evolution applied to every unprecedented mechanic below (or state `None — all mechanics covered by DESIGN-###`)
- [ ] `FP-09` Narrative Tempo, Reading Load & Irreversible Commitment Guardrails (concurrent timed dialogue + configurable timer grace, `Hold-to-Commit` `~0.75s` for irreversible narrative/economy/crafting commits, glare-controlled legible comic/log cards, zero gratuitous physical busywork)
- [ ] `FP-10` Stereo Visual-Budget, Worldspace Telemetry Culling & Live Co-op Continuity (center-frustum `~55°` damage/health-bar culling + edge fade, diegetic cues over fullscreen stealth/fury filters, 360° peripheral threat arcs, translucent Co-op menus & safe boss-warp fade + release-to-rearm)

| Novel Mechanic (No `DESIGN-###` Precedent) | Input Axes (Active `FP-##` Variables) | Derived VR Mode & Fallback |
| --- | --- | --- |
| *(e.g., Time-rewind dial)* | *(Free head / 1:1 scale / High glance × Low density / Med freq × Low crisis / Visible 3D prop)* | *(Wrist-turn 3D chronometer dial + detent haptics + spatial tick + stick fallback)* |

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
