# Controls & Technical Mapping — {{GAME_NAME}} (`{{GAME_SLUG}}`)

Updated: {{DATE}}
**Prerequisite & role:** Complete this document **after** `VR_DESIGN.md` has been `APPROVED` by the independent `VR Experience Reviewer` SubAgent. While `VR_DESIGN.md` captures the pure, uncompromised VR experience vision, **`CONTROLS.md` maps that design onto confirmed hooks (`RESEARCH.md`), concrete VR controller bindings, live tunables, button fallbacks, and observable verification criteria**. If a hook cannot yet support an ideal feature from `VR_DESIGN.md`, keep `VR_DESIGN.md` intact and log the temporary engineering fallback/deferral explicitly in `DECISIONS.md`. Read `.agents/skills/vr-controls-design/` in full (~59 KB) during design; use `vrmod.py lookup --controls "<topic>"` for quick recall during debugging.

## 1. Progressive VR completeness tiers

Build and verify in order — never stack T3/T4 interactions on top of an unproven T1 camera or T2 comfort baseline:

- [ ] **T1 — Camera & Stereo**: 6DoF head tracking, true stereo, correct world scale/IPD, zero unintended roll.
- [ ] **T2 — Comfort, HUD & Baseline Controls**: forced camera takeovers neutralized, turning/locomotion comfort defaults, readable HUD/menus/cutscenes, full baseline playability.
- [ ] **T3 — Tracked Aim, Hands & Object Interaction**: decoupled hand aiming, grabbing/tools/levers/doors, body zones (holsters/belts), throwables/consumables where supported by confirmed hooks.
- [ ] **T4 — Physics Hands & Body IK** *(optional, only if hooks & skeleton support it)*: colliding hands, weapon two-handing/reloads, upper-body or full-body IK with calibration.

## 2. Camera & input mode per gameplay context

Choose camera and input independently for each context the game actually has:

| Context | Camera mode | Input mode | Confirmed hook(s) | Notes / transitions |
| --- | --- | --- | --- | --- |
| On foot / exploration | TBD | TBD | `[UNKNOWN]` | |
| Combat / tools | TBD | TBD | `[UNKNOWN]` | |
| Object / puzzle interaction | TBD | TBD | `[UNKNOWN]` | |
| Vehicles / mounts *(if any)* | TBD | TBD | `[UNKNOWN]` | |
| Menus / inventory / map | TBD | TBD | `[UNKNOWN]` | |
| Cutscenes / dialogue | TBD | TBD | `[UNKNOWN]` | |

## 3. Action sorting table

Dump the game's real bindings before filling this table. Every physical/gesture action should keep a button fallback.

| Game action | Context | Native input | Placement (`button` / `body` / `drop`) | Proposed VR input | Integration route | Observed game outcome |
| --- | --- | --- | --- | --- | --- | --- |
| *(populate after research)* | | | | | | |

### 3.1 Native Button Ownership vs. Mod Intercept/Pass-Through Matrix *(Mandatory)*

Audit **every** physical controller button, trigger, grip, shoulder, menu button, and stick axis before writing input-hook or XInput-masking code so mod shortcuts never silently break native prompts, tools, or vehicle controls (`BUG-025`-class button-masking regressions):

- **Zero Silent Masking Rule:** Never zero, mask, or swallow a native button/trigger/axis unless the mod **fully owns and re-implements every native role** of that input across all gameplay contexts (on-foot, tools, vehicles, menus, dialogues).
- **Context-Gated Intercepts:** When a mod action shares a native button (e.g., grip/trigger/shoulder/menu), gate interception strictly to the exact mod context (or chord/hold) and pass raw native input cleanly through in all other states.
- **Release-to-Rearm & World-First Priority:** Intercepted inputs must require release-to-rearm across state transitions, and shared-button body zones must yield to focused world interactables.

| Physical Button / Trigger / Axis | Native Game Role(s) (All Contexts) | Mod Action (if any) | Ownership (`Pass-Through` / `Context-Gated Intercept` / `Full Mod Ownership`) | Conflict & Pass-Through Guard |
| --- | --- | --- | --- | --- |
| *(e.g., Left Trigger / LT)* | *(Tool zoom / Vehicle brake)* | *(None / Wrist quick-open chord)* | *(Pass-Through)* | *(Never masked; raw trigger always reaches native tool & vehicle handlers)* |
| *(e.g., Right Grip / RB)* | *(Context interact / Climb hold)* | *(Holster grab when unfocused)* | *(Context-Gated Intercept)* | *(World interactable focused -> pass-through; holster grab only when world target empty + release-to-rearm)* |

## 4. Mandatory comfort & anti-nausea checklist

Any nausea-inducing defect is **Severity 1** and preempts new features (`vr-feedback-loop`).

### Three-State VR Camera & Comfort Law (`Full 2D > 3D + Dynamic Vignette > Full 3D VR`)
- [ ] **State 1 (Full 3D VR, no forced vignette):** head bob, sprint/idle/breathing/seated sway, `CameraShake`, hit flinch, recoil, and ambient micro-oscillations 100% stripped off the head pose; calm/moderate vehicles/platforms with a stable foreground visual reference (cockpit, dashboard, windshield/A-pillars, cabin, elevator cage, boat rail) exempt from forced vignette (optional user override only)
- [ ] **State 2 (3D VR + Dynamic Comfort Vignette):** free head-look during stick movement/sprint or unanchored/high-acceleration/rough passive traversal (grappling hooks, ziplines, jump pads, free-fall/drops, slides/dashes, open-air high-speed/rough vehicles) — 100% strip game Roll, forced pitch-to-anchor, `CameraShake`, and FOV warp (level horizon) with smooth continuous vignette scaled by linear/vertical acceleration & angular velocity (live-adjustable and disableable in quick settings); grappling hooks/ziplines use 6-DOF hand-aim + anchor highlight + haptics (+ button fallback; optional Blink-Grapple obeys collision & `S_before \ S_after` trigger-exit symmetry)
- [ ] **State 3 (Full 2D Cinema plane):** world-locked stationary flat 2D plane (`UI_FollowView=false`, frozen HMD rotation into 2D camera) ONLY when the game genuinely forces/locks head orientation and clean 3D decoupling (or stand-beside 3D view) is unavailable (cutscenes, locked-look climbs/mantles/finishers/get-ups/falls, forced roll, post-load flyovers), with `< 0.25 s` anti-flicker hysteresis (ignoring brief jolts & corner HUD toasts) and prompt release when look-lock ends or control returns
- [ ] Death / ragdoll / respawn / loading transitions never yank the headset view

### Locomotion, turning & posture
- [ ] Comfort-first defaults enabled (snap turn with configurable angle, smooth turn optional)
- [ ] Default locomotion follows HL2-style hybrid (head- or controller-relative smooth walking + Jump-Only Teleport for jumps/gaps/ledges/vents with crouch clearance & edge safety; no Full/Pure Teleport unless owner-requested); every teleport path preserves upfront trigger audits, collisions/walkability, unconditional `S_before \ S_after` `Trigger Exit` + portal bridging, and interaction distance guards
- [ ] Continuous dynamic vignette tuned for State 2 artificial/unanchored motion (exempting State 1 stable cockpit/cabin visual-reference vehicles unless user opts in)
- [ ] Seated and standing/roomscale height offset + recenter binding supported
- [ ] OpenXR `grip/pose` hand ergonomics verified (vertical handshake grip — thumbs `+Y`, palms inward, natural curved fingers, wrist UI on inner wrist — never flat palm-down "spatula" hands)

### UI, HUD & spatial audio
- [ ] Zero-depth screen-space HUD eliminated (converted to world/body-anchored, depth-offset layer, or floating panel)
- [ ] Full-screen damage/vignette overlays rebuilt at reduced strength or disabled to avoid eye strain
- [ ] Spatial audio listener bound to headset pose (not decoupled flat camera)
- [ ] On-screen control prompts updated or documented for the active VR controller family
- [ ] All mod-added VR text (menus, settings, prompts, tooltips, diegetic labels) supports **English + Simplified Chinese** (when game has official Chinese or a Chinese patch), auto-detecting runtime language with verified CJK font fallback (no `□□□` tofu glyphs) and safe coexistence on top of the localization patch

## 5. Live tunables & human decisions

Record every threshold, offset, deadzone, and handedness setting as a live config value (never hardcoded constants), and log approved feel choices in `DECISIONS.md`:

- Dominant hand / left-handed support: TBD
- Snap turn increment / smooth turn speed: TBD
- Vignette strength / fade behavior: TBD
- Body zone / holster calibration offsets (if T3+): TBD
- Hand pose tuning (`HandRollOffsetDeg` / `HandPitchOffsetDeg`, if T3+): TBD
- Mod UI language (`auto | en | zh`, default `auto` following English vs. official Chinese / Chinese patch): TBD
