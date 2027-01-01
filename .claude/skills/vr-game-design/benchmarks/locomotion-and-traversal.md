# Locomotion & Traversal VR Benchmarks (`DESIGN-001`–`DESIGN-007`)

Structured pattern cards for on-foot traversal, grappling, ziplines, portals, climbing, zero-G, and stealth movement. All patterns obey VRModmaker's **HL2 Hybrid Locomotion Policy**, **Three-State VR Camera & Comfort Law**, and **`S_before \ S_after` trigger symmetry**.

## DESIGN-001: HL2 Hybrid Locomotion (Smooth Walk + Jump-Only Teleport)

- **Keywords:** locomotion, smooth walking, jump-only teleport, slope, teleport, hybrid locomotion, crouch, vent clearance, ledge, edge safety, 2d vehicle fallback, hl2vr, half-life 2, on-foot
- **Benchmarks:** *Half-Life 2 VR Mod*
- **Core VR Pattern:** Drive normal traversal with smooth thumbstick walking (head-relative default, controller-relative option) and snap turn (30°/45° default, smooth turn option); replace awkward flat platforming jumps with **Jump-Only Teleport** (hold jump/arc button to project a parabolic arc onto valid ledges, gaps, or raised platforms, auto-checking crouch-aware head clearance for low vents/ducts and ledge edge safety); add physical crouch + button crouch toggle; provide an instant world-locked 2D cinema fallback option for violently pitching/rolling open vehicles when 3D driving feels rough.
- **When to Use:** Default baseline for almost all first-person on-foot exploration, FPS, action-adventure, and narrative games with jumps, gaps, vents, or occasional vehicle chapters.
- **Flat-to-VR Pitfalls & Guardrails:** Do **not** ship Full/Pure Teleport locomotion by default (breaks flat trigger volumes and level pacing unless explicitly requested by the human owner). Every Jump-Only Teleport MUST validate walkable collision (no bare-coordinate warp), emit unconditional `S_before \ S_after` `Trigger Exit` + doorway/portal bridging, and keep interaction distance guards intact. Under the 3-State Camera Law, stick walk uses State 2 (live-tunable/disableable comfort vignette + 100% stripped headbob/shake), while calm enclosed vehicles stay in State 1 (visual-reference exemption) and only genuinely look-locked or extreme-roll vehicles escalate to State 3 2D Cinema.
- **Related Rules:** [defaults.md](../../vr-controls-design/topics/defaults.md), [camera-takeovers.md](../../vr-controls-design/topics/camera-takeovers.md), [first-person-full-motion.md](../../vr-controls-design/archetypes/first-person-full-motion.md)

## DESIGN-002: Grappling Hooks, Pendulum Swing & Horizon-Locked Flight

- **Keywords:** grapple, grappling hook, swing, pendulum, tether, air flight, momentum, jetpack, hookshot, windlands, swarm, jet island, dynamic vignette, horizon lock, blink-grapple
- **Benchmarks:** *Windlands 1 & 2*, *Swarm*, *Jet Island*
- **Core VR Pattern:** Aim the grappling hook directly with the 6-DOF hand controller (never head-gaze locked) with a crisp world-space anchor highlight, magnetic snap cone on valid grapple points, and a short haptic tick (`15–25 ms`) on lock-on and latch; keep an ergonomic button fallback for quick-fire/reel-in; preserve natural pendulum swing momentum while keeping the horizon strictly locked upright (zero camera roll, zero forced pitch-to-anchor, zero speed-FOV warp); optionally offer a **Blink-Grapple** comfort mode that fires the visual tether and cleanly warps to the landing point for motion-sensitive players.
- **When to Use:** First-person action, platforming, traversal, or sci-fi games with grappling hooks, web-swinging, hookshots, or high-speed tethered aerial arcs.
- **Flat-to-VR Pitfalls & Guardrails:** Strictly **State 2 (3D VR + Dynamic Comfort Vignette)** during grapple launch and swing — drive a smooth continuous vignette gradient from instantaneous linear/vertical acceleration and angular velocity (live-adjustable and disableable), while 100% stripping roll, forced pitch-to-anchor, `CameraShake`, and FOV warp. Escalate to State 3 (world-locked 2D Cinema) ONLY if a post-grapple mantle/finisher genuinely locks head orientation. If optional Blink-Grapple is offered, it MUST obey walkable collision checks and unconditional `S_before \ S_after` `Trigger Exit` symmetry so skipped mid-air/doorway triggers never leak.
- **Related Rules:** [camera-takeovers.md](../../vr-controls-design/topics/camera-takeovers.md), [defaults.md](../../vr-controls-design/topics/defaults.md), [interaction-patterns.md](../../vr-controls-design/topics/interaction-patterns.md)

## DESIGN-003: Ziplines, Vertical Traversal & Drilling Mobility

- **Keywords:** zipline, cable, vertical traversal, drill, tunnel, jump pad, rail, slide, co-op, deep rock galactic, drg vr, passive rail
- **Benchmarks:** *Deep Rock Galactic VR Mod*
- **Core VR Pattern:** Allow players to aim zipline anchors and traversal tools freely in 6-DOF with clear valid/invalid trajectory previews; when riding a zipline or rail, preserve full 360° free head-look and independent two-hand aiming/shooting while gliding along the cable; bind direction-reverse and dismount to unmistakable, release-to-rearm buttons with tactile rumble on cable catch; for physical terrain drilling or excavation tools, use dual-hand forward thrust posture with modulated continuous vibration and particles pushed cleanly out of the near-eye clip plane.
- **When to Use:** Vertical cave/industrial shooters, co-op extraction games, or platformers featuring ziplines, jump pads, rail grinds, or terrain-carving mobility tools.
- **Flat-to-VR Pitfalls & Guardrails:** Ziplines and jump pads are unanchored passive traversal -> **State 2 (3D VR + Dynamic Comfort Vignette)** with strictly level horizon, zero forced facing toward the cable end, and smooth acceleration-driven vignette (no State 3 2D Cinema needed because head orientation remains free). Strip camera shake during drilling/explosions completely (convey intensity via controller haptics + spatial audio instead of visual rattle).
- **Related Rules:** [camera-takeovers.md](../../vr-controls-design/topics/camera-takeovers.md), [defaults.md](../../vr-controls-design/topics/defaults.md), [combat.md](../../vr-controls-design/topics/combat.md)

## DESIGN-004: Momentum Flings, Portal Horizon Reset & Gravity Transitions

- **Keywords:** portal, momentum fling, gravity shift, wall walk, launch, free-fall, drop, orientation reset, portal 2 vr, upside down, teleportation puzzle
- **Benchmarks:** *Portal 2 VR Mod*
- **Core VR Pattern:** Keep the player's VR horizon strictly upright during high-speed portal exits and aerial flings — smoothly and rapidly snap/align pitch and roll to world-up immediately upon portal emergence instead of tumbling the player's view; aim portal/tool shots with decoupled 6-DOF hand rays and clean color-coded surface placement previews; pair free-fall and high-velocity launch arcs with automatic comfort vignetting plus an optional comfort-blink transition for inverted ceiling-to-floor portals.
- **When to Use:** Spatial puzzle-platformers, sci-fi shooters, or gravity-bending levels with portals, launch pads, extreme drops, or sudden orientation flips.
- **Flat-to-VR Pitfalls & Guardrails:** Never rotate the player's roll/pitch axis with an angled exit portal in 3D VR (instant severe nausea). Hold **State 2 (3D + Dynamic Vignette)** with locked upright horizon during momentum flings and free-fall; escalate briefly to **State 3 (world-locked 2D Cinema)** or comfort fade ONLY if an un-decoupleable forced orientation/gravity-flip animation takes over head rotation (`>= 0.25 s`). Ensure portal/teleport crossings preserve `S_before \ S_after` trigger symmetry and portal/doorway volume continuity.
- **Related Rules:** [camera-takeovers.md](../../vr-controls-design/topics/camera-takeovers.md), [defaults.md](../../vr-controls-design/topics/defaults.md), [interaction-patterns.md](../../vr-controls-design/topics/interaction-patterns.md)

## DESIGN-005: Physical Climbing, Anti-Clipping & Wrist Stamina Cues

- **Keywords:** climbing, ladder, ledge, mantle, parkour, stamina, grip, handhold, anti-clipping, the climb, horizon call of the mountain
- **Benchmarks:** *The Climb 1 & 2*, *Horizon Call of the Mountain*
- **Core VR Pattern:** Let players physically grab ledges, rungs, and climbing holds with hand grip triggers, pulling the body smoothly along the hand delta (hand-over-hand); render stamina/grip fatigue diegetically on the wrist/gloves (chalk dust, pulsing meter, subtle rising haptic heartbeat) rather than floating corner bars; prevent face-into-wall clipping by gently pushing the head collider off rock/ladder surfaces (or fading to soft vignette on penetration) and auto-mantling smoothly onto the top ledge once chest height clears the rim; always keep a classic stick-climb / button-climb accessibility fallback.
- **When to Use:** Games with ladders, rock climbing, vine walls, mantling sequences, or vertical exploration routes.
- **Flat-to-VR Pitfalls & Guardrails:** Avoid gorilla-arm exhaustion on long ladders by offering an optional "hold-grip + stick-up" assisted climb alongside hand-over-hand climbing. Under the 3-State Camera Law, free physical climbing stays in **State 1 / State 2** (zero forced head-pitch toward the ladder, gentle vignette on rapid vertical pull); if a flat game plays a forced look-locked mantle/ladder-mount animation that cannot be cleanly decoupled, cleanly switch to **State 3 (world-locked 2D Cinema)** with `< 0.25 s` hysteresis and immediate release once climbing control returns.
- **Related Rules:** [interaction-patterns.md](../../vr-controls-design/topics/interaction-patterns.md), [camera-takeovers.md](../../vr-controls-design/topics/camera-takeovers.md), [defaults.md](../../vr-controls-design/topics/defaults.md)

## DESIGN-006: Zero-G Push/Pull Locomotion & Wrist Thrusters

- **Keywords:** zero-g, zero gravity, spacewalk, eva, wrist thruster, push off, floating, surface grab, microgravity, lone echo
- **Benchmarks:** *Lone Echo 1 & 2*
- **Core VR Pattern:** Replace walking with tactile surface-based locomotion: grab any handrail, bulkhead, or asteroid surface with grip triggers to pull yourself forward, anchor in place, or flick-push off with natural momentum; pair with precision directional wrist thrusters (subtle boost/brake mapped to thumbstick/trigger) for open-void traversal; place core status and tool switches directly on the forearms/wrists so hands remain inside the player's natural workspace.
- **When to Use:** Space-station exploration, EVA/zero-G chapters, underwater/microgravity drift segments, or tactile sci-fi navigation without a floor.
- **Flat-to-VR Pitfalls & Guardrails:** Default to **upright horizon lock (yaw-only turning)** and keep full 6-DOF roll/pitch rotation strictly opt-in (comfort toggle), because uncontrolled 3-axis spin causes rapid motion sickness. Keep calm interior grab-and-glide inside enclosed station modules in **State 1** (clear cabin visual references, zero forced vignette), and engage **State 2** dynamic comfort vignette only during high-acceleration booster burns or rapid open-space drift.
- **Related Rules:** [interaction-patterns.md](../../vr-controls-design/topics/interaction-patterns.md), [defaults.md](../../vr-controls-design/topics/defaults.md), [camera-takeovers.md](../../vr-controls-design/topics/camera-takeovers.md)

## DESIGN-007: Stealth Physical Lean/Peek, Lockers & Terminals

- **Keywords:** stealth, lean, peek, hide, locker, cabinet, crouch, cover, terminal, horror stealth, alien isolation, mothervr, anti-clip
- **Benchmarks:** *Alien: Isolation (MotherVR)*
- **Core VR Pattern:** Turn physical head lean and physical crouching into real stealth peeking around corners, over desks, and through locker vents without pressing a dedicated lean button (keeping stick/button crouch + lean as seated fallbacks); allow natural head positioning inside hiding spots while preventing solid-wall clipping via soft push-back or black-out proximity fade so players cannot cheat through geometry; render in-world security terminals, motion trackers, and keypads as true 3D spatial objects readable at comfortable arm's length.
- **When to Use:** Stealth-action, immersive sims, survival horror, and tactical games with cover peeking, hiding lockers, vents, and diegetic security terminals.
- **Flat-to-VR Pitfalls & Guardrails:** Strip 100% of "breathing sway", "heartbeat headbob", and forced lean-in camera zooms on terminals (**State 1** full 3D VR). When the game triggers a forced look-locked locker entry, vent crawl-in, or lethal ambush grab animation that cannot be cleanly decoupled, switch immediately to **State 3 (world-locked 2D Cinema)** and release back to 3D the instant free head-look resumes inside the locker or after recovery.
- **Related Rules:** [camera-takeovers.md](../../vr-controls-design/topics/camera-takeovers.md), [defaults.md](../../vr-controls-design/topics/defaults.md), [interaction-patterns.md](../../vr-controls-design/topics/interaction-patterns.md)
