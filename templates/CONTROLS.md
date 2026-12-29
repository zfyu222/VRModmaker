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

## 4. Mandatory comfort & anti-nausea checklist

Any nausea-inducing defect is **Severity 1** and preempts new features (`vr-feedback-loop`).

### Forced camera takeovers (neutralize or fade)
- [ ] Head bob & sprint/idle sway disabled or decoupled
- [ ] Camera shake, hit flinch & recoil kept off the head pose (move weapon, never the head)
- [ ] Zero game-driven roll on the head camera in every state
- [ ] Scripted animations (executions, vaults, climbing, ladders, dialogue, lock-on) handled via world-moves-under-fixed-head, comfort fade, or virtual screen
- [ ] Death / ragdoll / respawn / loading transitions never yank the headset view
- [ ] Cutscenes & full-screen videos presented cleanly (virtual screen / free head)

### Locomotion, turning & posture
- [ ] Comfort-first defaults enabled (snap turn with configurable angle, smooth turn optional)
- [ ] Locomotion direction selectable (head- or controller-relative); teleport where appropriate (preserving collisions, unconditional `S_before \ S_after` `Trigger Exit` symmetry, and interaction distance guards)
- [ ] Optional comfort vignette / tunneling during artificial motion or vehicle turns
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
