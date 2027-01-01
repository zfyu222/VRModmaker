# Classic VR Design Benchmarks — Master Index (`FP-01`..`FP-10` & `DESIGN-001`..`DESIGN-025`)

Use a **two-tier recall flow** during `VR_DESIGN.md` creation and `VR Experience Reviewer` audits (all KB cards and `vrmod.py lookup` queries are **English-only**):

1. **Tier 0 — Always-Read Evolvable Generative Compass (load in full for EVERY game, <8 KB):** [FIRST_PRINCIPLES.md](FIRST_PRINCIPLES.md) (`FP-01`+, currently `FP-01`–`FP-10`) — an open, bottom-up, evolvable set of orthogonal perceptual/physical decision axes distilled from classic VR games/mods and headset evidence (plus `FP-08` novel-mechanic derivation & axis-evolution protocol).
2. **Tier 1 — On-Demand Precedent Cards (`DESIGN-001`–`DESIGN-025`):** query via `.venv\Scripts\python.exe vrmod.py lookup --design "<english-query>"` (English keywords/phrases only) and read only the matched `DESIGN-###` card(s).

## Tier-0 Always-Read Generative Axes ([FIRST_PRINCIPLES.md](FIRST_PRINCIPLES.md))

| ID | Generative Axis / Protocol | Input Variables -> Derived VR Output |
| --- | --- | --- |
| `FP-01` | Camera & Vestibular Comfort | `Head Orientation × Foreground Anchor × Passive Accel/Jump` -> Full 3D / 3D+Vignette / Stand-Beside 3D / World-Locked 2D Cinema; remote drones/probes default to in-world 3D monitor |
| `FP-02` | Optical, Scale & Embodiment Hygiene | `Stereo Depth × Magnified Optics × World/Miniature Scale` -> 1:1 or diorama scale, PiP optics (never FOV zoom), near-clip clearance & dark-room glare clamp for helmets/visors/carried props |
| `FP-03` | Spatial Information & UI Placement | `Glance Frequency × Info Density` -> Diegetic on Object / Wrist-Body Glance / Handheld 3D Prop / World-Space 3D Panel |
| `FP-04` | Sensorimotor Channel Decoupling | `Head = 360° Look`, `6-DOF Hands = Aim/Ray`, `Stick = Move` (zero neck-as-mouse, `camera_hijack_deg <= 2.0`, decoupled-pitch gaze/hand raycast re-injection) |
| `FP-05` | Interaction Physicality & Visible-Prop Gate | `Freq & Crisis × Fatigue × Real Visible 3D Prop?` -> Pure Physical / Hybrid Intent-Assisted / Crisp Button (no invisible-prop miming) |
| `FP-06` | Locomotion & World-Invariant Conservation | HL2 Hybrid default (no default full teleport); conserve collision, `S_before \ S_after` trigger exits, reach bounds, native button ownership |
| `FP-07` | Multimodal Feedback & Non-Forced Attention | Visual + `15–25 ms` Haptics + Spatial Audio; non-forced 360° audio/lighting/sightline guidance (zero head-yank); world-first priority |
| `FP-08` | Novel-Mechanic Derivation & Axis Evolution | Sweep all active axes for unprecedented mechanics (`VR_DESIGN.md`), and add/refine `FP-##` axes when headset evidence uncovers new dimensions |
| `FP-09` | Narrative Tempo, Reading Load & Irreversible Commitment | Non-blocking timed dialogue + timer grace, `Hold-to-Commit` (~0.75s) for irreversible narrative/economy/crafting commits, legible glare-controlled comic/log cards, zero gratuitous busywork |
| `FP-10` | Stereo Visual-Budget, Telemetry Culling & Live Co-op | `Entity/VFX Density × Stereo Depth × Pauseability` -> center-frustum (`~55°`) culling + edge fade, diegetic cues over fullscreen filters, 360° threat arcs, translucent Co-op menus & safe boss-warp fade + release-to-rearm |

## Tier-1 Topic Files (`DESIGN-001`–`DESIGN-025`)

| File | Scope | Cards |
| --- | --- | --- |
| [locomotion-and-traversal.md](locomotion-and-traversal.md) | Hybrid walking/jump-teleport, grappling, ziplines, portals, climbing, zero-G, stealth lean | `DESIGN-001`–`DESIGN-007` |
| [combat-weapons-and-physics.md](combat-weapons-and-physics.md) | Weapon wheels, holsters, 2H grips, reload modes, PiP scopes, archery, melee/shields, retro FPS/saber, hyper-kinetic arena combat | `DESIGN-008`–`DESIGN-013`, `DESIGN-024` |
| [tools-vehicles-and-cockpits.md](tools-vehicles-and-cockpits.md) | Belt tools, underwater PDA, cockpits/flight sims, walking-sim map/walkie-talkie, survival building & boats | `DESIGN-014`–`DESIGN-017` |
| [ui-inventory-narrative-and-puzzles.md](ui-inventory-narrative-and-puzzles.md) | Gravity gloves/wrist HUD, IK & 3D orb wheels, physical backpacks, 2D cinema cutscenes, near-field puzzles, 3rd-person/tabletop, looter-RPG workbench | `DESIGN-018`–`DESIGN-023`, `DESIGN-025` |

## Master Routing Table (Mechanic / Genre / Pain Point -> `DESIGN-###`)

| ID | Mechanic / Pain Point | Exemplary Benchmarks | Topic File |
| --- | --- | --- | --- |
| `DESIGN-001` | Hybrid locomotion, smooth walk + Jump-Only Teleport, slopes, crouch/vents, edge safety, 2D vehicle fallback | *Half-Life 2 VR Mod* | [locomotion-and-traversal.md](locomotion-and-traversal.md#design-001-hl2-hybrid-locomotion-smooth-walk--jump-only-teleport) |
| `DESIGN-002` | Grappling hooks, pendulum swing, horizon lock, dynamic accel vignette, Blink-Grapple | *Windlands 1 & 2*, *Swarm*, *Jet Island* | [locomotion-and-traversal.md](locomotion-and-traversal.md#design-002-grappling-hooks-pendulum-swing--horizon-locked-flight) |
| `DESIGN-003` | Ziplines, vertical shaft traversal, drilling, co-op flat-to-VR mobility | *Deep Rock Galactic VR Mod* | [locomotion-and-traversal.md](locomotion-and-traversal.md#design-003-ziplines-vertical-traversal--drilling-mobility) |
| `DESIGN-004` | Momentum flings, portal horizon reset, gravity/orientation transitions | *Portal 2 VR Mod* | [locomotion-and-traversal.md](locomotion-and-traversal.md#design-004-momentum-flings-portal-horizon-reset--gravity-transitions) |
| `DESIGN-005` | Physical climbing, anti-clipping, wrist/hand stamina cues | *The Climb 1 & 2*, *Horizon Call of the Mountain* | [locomotion-and-traversal.md](locomotion-and-traversal.md#design-005-physical-climbing-anti-clipping--wrist-stamina-cues) |
| `DESIGN-006` | Zero-G push/pull locomotion, wrist thrusters, surface hand contact | *Lone Echo 1 & 2* | [locomotion-and-traversal.md](locomotion-and-traversal.md#design-006-zero-g-pushpull-locomotion--wrist-thrusters) |
| `DESIGN-007` | Stealth physical lean/peek, hiding lockers, diegetic terminals | *Alien: Isolation (MotherVR)* | [locomotion-and-traversal.md](locomotion-and-traversal.md#design-007-stealth-physical-leanpeek-lockers--terminals) |
| `DESIGN-008` | Fast weapon wheels (radial/over-shoulder/wrist-flick) & physical holsters | *Half-Life 2 VR Mod*, *Half-Life: Alyx*, *Vertigo 2* | [combat-weapons-and-physics.md](combat-weapons-and-physics.md#design-008-fast-vr-weapon-wheels--physical-holsters) |
| `DESIGN-009` | Two-handed magnetic foregrip snap, arcade hip-reload vs manual mag/bolt | *Half-Life 2 VR Mod*, *Pavlov*, *Vertigo 2* | [combat-weapons-and-physics.md](combat-weapons-and-physics.md#design-009-two-handed-magnetic-grip--dual-mode-reloading) |
| `DESIGN-010` | True stereoscopic PiP sniper scopes, binoculars/telemeter optical zoom, virtual gunstock, cheek-weld stability | *Onward*, *Contractors*, *Ghosts of Tabor* | [combat-weapons-and-physics.md](combat-weapons-and-physics.md#design-010-stereoscopic-pip-sniper-scopes--virtual-gunstock) |
| `DESIGN-011` | VR archery draw anchor, bow sight clearance, assisted vs realistic trajectory | *The Lab: Longbow*, *In Death: Unchained* | [combat-weapons-and-physics.md](combat-weapons-and-physics.md#design-011-vr-archery-draw-anchor--trajectory-assist) |
| `DESIGN-012` | Velocity/weight-gated melee, shields, parry & throw assist | *Boneworks* / *Bonelab*, *Blade & Sorcery*, *Asgard's Wrath 2*, *TWD: Saints & Sinners* | [combat-weapons-and-physics.md](combat-weapons-and-physics.md#design-012-physics-gated-melee-shields--throw-assist) |
| `DESIGN-013` | Retro/arcade high-speed FPS ergonomics, low-latency aiming & lightsaber throw | *Team Beef (Doom 3 / Jedi Knight II)* | [combat-weapons-and-physics.md](combat-weapons-and-physics.md#design-013-retro-arcade-fps-ergonomics--lightsaber-combat) |
| `DESIGN-014` | Physical belt tools, diegetic scanner/detector/telemeter/translator, handheld PDA, underwater comfort | *Outer Wilds NomaiVR*, *Subnautica SubmersedVR* | [tools-vehicles-and-cockpits.md](tools-vehicles-and-cockpits.md#design-014-physical-belt-tools-diegetic-scanners--underwater-comfort) |
| `DESIGN-015` | Cockpits, virtual stick/throttle/switches, visual-reference vignette exemption | *VTOL VR*, *Elite Dangerous*, *MSFS*, *No Man's Sky VR* | [tools-vehicles-and-cockpits.md](tools-vehicles-and-cockpits.md#design-015-cockpits-virtual-flight-controls--visual-reference-exemption) |
| `DESIGN-016` | Narrative walking-sim gold standard: walkie-talkie/radio dialogue, comic journal/codex, paper map + compass, rappelling | *Firewatch VR (TwoForksVR)* | [tools-vehicles-and-cockpits.md](tools-vehicles-and-cockpits.md#design-016-narrative-walking-sim-walkie-talkie-paper-map--rappelling) |
| `DESIGN-017` | Survival/crafting 3D spatial building preview, physical harvesting, boat helm | *Valheim VR (VHVR)* | [tools-vehicles-and-cockpits.md](tools-vehicles-and-cockpits.md#design-017-survival-crafting-3d-building-harvesting--boat-helm) |
| `DESIGN-018` | Gravity gloves flick-pull, wrist HUD, wrist pockets, physical syringe/grenade | *Half-Life: Alyx*, *Dead Space* | [ui-inventory-narrative-and-puzzles.md](ui-inventory-narrative-and-puzzles.md#design-018-distance-flick-pull-wrist-hud--quick-consumables) |
| `DESIGN-019` | Distance pull, over-shoulder stow, full-body IK & collision, 3D spatial orb wheel | *Skyrim VR + HIGGS + VRIK + PLANCK + Spell Wheel VR* | [ui-inventory-narrative-and-puzzles.md](ui-inventory-narrative-and-puzzles.md#design-019-distance-pull-full-body-ik--3d-spatial-orb-wheel) |
| `DESIGN-020` | Physical chest/hip pouches, over-shoulder backpack, handheld detector/scanner/map/notebook | *Into the Radius* | [ui-inventory-narrative-and-puzzles.md](ui-inventory-narrative-and-puzzles.md#design-020-chesthip-pouches-physical-backpack--handheld-notebook) |
| `DESIGN-021` | World-locked 2D cinema cutscenes, wake-up/camera takeovers, remote drones/probes, world-space panels, horror ergonomics | *Resident Evil 4 VR*, *Praydog RE2/3/7/8 VR* | [ui-inventory-narrative-and-puzzles.md](ui-inventory-narrative-and-puzzles.md#design-021-world-locked-2d-cinema-cutscenes-spatial-panels--horror-ergonomics) |
| `DESIGN-022` | Tactile near-field puzzles, consoles/switches/dials, handheld scanner/flashlight/journal, pure seated comfort | *Red Matter 1 & 2*, *The Room VR*, *I Expect You To Die*, *Phasmophobia* | [ui-inventory-narrative-and-puzzles.md](ui-inventory-narrative-and-puzzles.md#design-022-tactile-near-field-puzzles-investigation-tools--seated-comfort) |
| `DESIGN-023` | Third-person embodied presence, tabletop grab-to-pan/rotate/zoom, diorama UI | *Moss*, *Demeo*, *Astro Bot* | [ui-inventory-narrative-and-puzzles.md](ui-inventory-narrative-and-puzzles.md#design-023-third-person-embodied-presence--tabletop-diorama-ui) |
| `DESIGN-024` | Hyper-kinetic arena combat: Akimbo dual-wielding, air-dash/double-jump, solo `simDt` bullet-time, horizon-locked 360° spin specials, resting-hand holster rule | *Hellsweeper VR*, *Sairento VR*, *SUPERHOT VR*, *Shadow Warrior 2 VR* | [combat-weapons-and-physics.md](combat-weapons-and-physics.md#design-024-hyper-kinetic-arena-combat-akimbo-dual-wielding-air-dashdouble-jump-bullet-time--horizon-locked-spin-specials) |
| `DESIGN-025` | Looter-RPG Hold-to-Sweep bulk loot vacuum, side-by-side stat/gem workbench, `Hold-to-Commit` sell/crafting triage, safe hub fast-travel & Co-op boss warp | *Shadow Warrior 2 VR*, *Borderlands 2 VR*, *Skyrim VR SkyUI* | [ui-inventory-narrative-and-puzzles.md](ui-inventory-narrative-and-puzzles.md#design-025-looter-rpg-bulk-loot-vacuum-side-by-side-stat-workbench--crafting-triage) |
