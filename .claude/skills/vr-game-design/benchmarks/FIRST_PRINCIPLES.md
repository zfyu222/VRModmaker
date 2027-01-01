# VR Design First Principles — Evolvable Generative Axes (`FP-01`+)

> **Tier-0 Always-Read (Open & Evolvable, English-Only KB):** Load before every `VR_DESIGN.md`. Open bottom-up orthogonal perceptual/physical axes from classic VR games/mods and headset evidence. **Evolution Rule:** add or refine `FP-##` axes whenever pilots or playtests reveal an unmodeled dimension.

## FP-01: Camera & Vestibular Comfort (Orientation × Anchor × Accel)

- **Keywords:** first principles, camera model, vestibular, cockpit exemption, vignette, 2d cinema, stand-beside 3d, wake-up, camera takeover, drone, remote drone, remote camera, remote probe, cctv
- **Benchmarks:** *HL2 VR*, *VTOL VR*, *RE4 VR*
- **Axes (`Full 2D > 3D+Vignette > Full 3D VR`):** `Free head + calm` OR `stable anchor (cockpit/cabin/lift/boat-rail) at calm-moderate speed` -> **State 1 Full 3D** (no forced vignette; 0 shake/bob/sway); `Free + stick/unanchored/high-accel` -> **State 2 3D + Accel Vignette** (0° roll/FOV warp, tunable); `Locked + decouplable` -> **Stand-Beside 3D**; `Locked + un-decouplable (>=0.25s)` -> **State 3 World-Locked 2D Cinema** (prompt release). Remote cameras (drones, probes, CCTV) default to an in-world State 1 3D monitor/periscope (horizon-locked drone view opt-in). Forced 360° spin melee specials prefer horizon-locked external VFX over State 3 2D cuts; bullet-time scales `simDt` only while keeping HMD & UI at full-rate `rawDt`.

## FP-02: Optical, Scale & Embodiment Hygiene (Depth × Optics × Scale)

- **Keywords:** first principles, optical hygiene, stereo depth, pip scope, binoculars, telemeter, optical zoom, world scale, embodiment, diorama, eye height, helmet, visor, helmet visor, mask, carry body, carried prop, glare, flare
- **Benchmarks:** *Onward*, *Contractors*, *Moss*, *Demeo*, *Skyrim VRIK*
- **Axes:** Keep true 1:1 scale & standing/seated eye-height parity in FP, or comfortable miniature scale in diorama/tabletop; render magnified optics via **world-space PiP lenses** (never main-HMD FOV zoom); keep full-body IK torso opt-in if seated clipping distracts. Head-worn/near-eye foreground occluders (helmets, visors, masks, carried large props) must respect near-clip clearance and clamp dark-room bright flare/glare sources against eye bloom.

## FP-03: Spatial Information & UI Placement (Glance × Density)

- **Keywords:** first principles, spatial ui, diegetic hud, wrist display, world-space panel
- **Benchmarks:** *Alyx*, *Dead Space*, *NomaiVR*, *SubmersedVR*
- **Axes (no face-pasted 2D HUD; EN+ZH player UI):** `High × Low` -> **Diegetic on Object**; `High × Med` -> **Wrist/Body-Glance**; `Med × Med-High` -> **Handheld 3D Prop**; `Low × High` -> **World-Space 3D Panel** (`0.8–2.0m`, 6-DOF ray, `scrimDist > txtDist`, `frontDot > 0`).

## FP-04: Sensorimotor Channel Decoupling (Gaze / Aim / Move)

- **Keywords:** first principles, decouple, gaze, aim, 6-dof, neck-as-mouse, laser, laser designator, decoupled pitch, gaze raycast
- **Benchmarks:** *Alyx*, *HL2 VR*, *DRG VR*
- **Rule:** `Head = 360° Look`, `6-DOF Hands = Aim/Ray`, `Stick = Move`. Never force neck-as-mouse or yank camera yaw/pitch on hand fire (`camera_hijack_deg <= 2.0`). When decoupled pitch separates HMD pitch from character body tilt, explicitly re-inject live HMD gaze or 6-DOF hand ray into native look-at/interactable raycasts so looking down/up never soft-locks interaction.

## FP-05: Interaction Physicality & Visible-Prop Gate (Freq × Crisis × Fatigue × Prop)

- **Keywords:** first principles, physicality model, gorilla arm, hybrid intent-assisted, prop visibility, invisible prop, miming
- **Benchmarks:** *Alyx*, *HL2 VR*, *HIGGS*, *TwoForksVR*, *Team Beef*
- **Axes (seated/left-handed + button fallback):** `Low-Med freq × Low crisis/fatigue` -> **Pure Physical 1:1**; `High freq/crisis × Mod reach` -> **Hybrid Intent-Assisted** (gravity-gloves, magnetic snap, radial/orb wheel, throw assist); `Extreme freq/reflex/grind/Gorilla-Arm` -> **Crisp Button**. **Visible-Prop Gate:** physicalize 1-click actions **only** when a visible non-static 3D prop/proxy moves in hand + haptics; else honest 1-click VR. High-volume looter-fountain pickups use Hold-to-Sweep cone vacuum, and Akimbo dual-wielding requires no-third-hand reload paths.

## FP-06: Locomotion & World-Invariant Conservation

- **Keywords:** first principles, world invariants, hl2 hybrid locomotion, jump-only teleport, slope, teleport, trigger symmetry
- **Benchmarks:** *HL2 VR*, *Portal 2 VR*, *Skyrim VR*
- **Conservation Law:** Default on-foot = **HL2 Hybrid** (smooth walk + Jump-Only Teleport; no default Full Teleport). Every teleport/Blink-Grapple conserves walkable collision, unconditional `S_before \ S_after` `Trigger Exit` + portal bridging, reach bounds, and native button ownership.

## FP-07: Multimodal Feedback & Non-Forced Attention Guidance

- **Keywords:** first principles, multimodal feedback, haptics, spatial audio, sightline, attention guidance
- **Benchmarks:** *Alyx*, *Into the Radius*, *The Room VR*, *TwoForksVR*
- **Compensation & Guidance Law:** Offset missing weight/detent on every state change (`hover/lock/grab/impact/reject`) with **Visual Highlight + Haptics (`15–25ms` tick; scaled rumble) + Spatial Audio** (release-to-rearm & world-first body-zone priority). Guide 360° attention via **non-forced spatial audio, lighting, diegetic cues, and NPC gaze** — never yank the head.

## FP-08: Novel-Mechanic Derivation & Axis Evolution Protocol

- **Keywords:** first principles, novel mechanic, unprecedented, derivation protocol, axis evolution
- **Benchmarks:** *NomaiVR*, *Moss*, *Lone Echo*
- **Protocol:** For any novel mechanic lacking a `DESIGN-###` card, never fall back to a flat port — sweep all active axes (`FP-01`+) to derive the VR mode and log it in `VR_DESIGN.md`; if an unmodeled dimension emerges, add/refine an `FP-##` axis here.

## FP-09: Narrative Tempo, Reading Load & Irreversible Commitment Guardrails

- **Keywords:** first principles, narrative tempo, reading load, hold-to-commit, dialogue, dialogue choice, branching dialogue, radio, comic, comic journal, codex
- **Benchmarks:** *Firewatch VR (TwoForksVR)*, *Half-Life: Alyx*, *Red Matter 2*
- **Rule:** Timed branching dialogue supports non-blocking selection while moving plus timer grace (`+25% / +100% / pause-on-open`). Irreversible narrative/moral/save commits require `Hold-to-Commit` (`~0.75s`). Extend `Hold-to-Commit` (`~0.75s`) to irreversible high-value economy/crafting actions (sell-all-junk, orb rerolls/upgrades). Dense text/logs/comics need legible depth-comfortable cards with glare-controlled backing; protect slow-burn narrative flow from gratuitous busywork.

## FP-10: Stereo Visual-Budget, Worldspace Telemetry Culling & Live Co-op Continuity

- **Keywords:** first principles, floating damage numbers, damage numbers, enemy health bar, health bar, visual clutter, stereo budget, fullscreen filter, stealth filter, fury filter, horde, 360 threat, coop, co-op, multiplayer, non-pausing menu, boss warp
- **Benchmarks:** *Shadow Warrior 2 VR*, *Deep Rock Galactic VR*, *Borderlands 2 VR*
- **Axes (`Entity/VFX Density × Stereo Depth × Pauseability`):** Cull dense worldspace damage numbers & enemy health bars to the center frustum (`~55°`) with edge fade-out and configurable density tiers; replace full-screen stealth/fury/low-HP filters with arm/edge stereo-safe diegetic cues; use 360° peripheral threat arcs + spatial audio priority; keep non-pausing Co-op menus translucent with hit-alert borders, disable solo slow-mo in Co-op, and auto-close + short fade + release-to-rearm on forced teammate boss warps.
