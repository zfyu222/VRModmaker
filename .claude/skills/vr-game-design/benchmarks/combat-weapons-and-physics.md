# Combat, Weapons & Physics VR Benchmarks (`DESIGN-008`–`DESIGN-013`)

Structured pattern cards for weapon switching, holsters, two-handed firearms, reloads, sniper scopes, archery, physics-gated melee, shields, and high-speed retro/saber combat.

## DESIGN-008: Fast VR Weapon Wheels & Physical Holsters

- **Keywords:** weapon wheel, radial wheel, quick swap, weapon switch, holster, over-shoulder, wrist flick, inventory wheel, fps, half-life 2 vr, half-life alyx, vertigo 2
- **Benchmarks:** *Half-Life 2 VR Mod*, *Half-Life: Alyx*, *Vertigo 2*
- **Core VR Pattern:** Replace flat number-key rows and slow pause menus with a crisp 3D spatial radial weapon wheel anchored to the weapon hand (hold wheel button + flick hand/stick toward a sector and release, confirmed by slice highlight + `15–25 ms` haptic tick); complement the wheel with 2–4 high-value physical body holsters (dominant hip sidearm, over-shoulder primary rifle/heavy, chest/off-hip utility) with generous grab cones and distinct haptic pulses on hover and stow so players never have to look down during firefights.
- **When to Use:** Shooters, action-RPGs, and survival games with 4+ weapons, gadgets, or frequent mid-combat switching.
- **Flat-to-VR Pitfalls & Guardrails:** Respect body-zone conflict priority — when the player's hand is focused on a world pickup or interactable, world interaction MUST take priority over an overlapping hip/chest holster sharing the grip button. Keep weapon-wheel activation release-to-rearm and unobstructed in world space (no 2D black-box overlay). Always ensure left-handed mirroring flips all holster and wheel hand assignments cleanly.
- **Related Rules:** [body-zones.md](../../vr-controls-design/topics/body-zones.md), [combat.md](../../vr-controls-design/topics/combat.md), [first-person-full-motion.md](../../vr-controls-design/archetypes/first-person-full-motion.md)

## DESIGN-009: Two-Handed Magnetic Grip & Dual-Mode Reloading

- **Keywords:** two-handed, rifle, foregrip, magnetic snap, reload, manual reload, arcade reload, hip reload, magazine, bolt, pump shotgun, half-life 2 vr, pavlov, vertigo 2
- **Benchmarks:** *Half-Life 2 VR Mod*, *Pavlov*, *Vertigo 2*
- **Core VR Pattern:** Support true 6-DOF decoupled weapon aiming with magnetic off-hand foregrip snap (bring off-hand near the barrel/forend and squeeze grip to stabilize the rifle along the two-hand vector, with adjustable pitch-angle offset); offer **two live-selectable reload modes** so both simulation fans and fast-paced players thrive: (1) **Manual VR Reload** (eject mag via button, grab fresh mag from hip/chest pouch, insert into magwell, rack slide/bolt/pump) and (2) **Arcade / Quick Hip-Reload** (eject/tap button + dip weapon briefly to hip pouch or press reload button for instant reload during hectic combat).
- **When to Use:** First-person shooters, tactical combat, and survival games with pistols, rifles, shotguns, and frequent reloading under pressure.
- **Flat-to-VR Pitfalls & Guardrails:** Never fake 6-DOF hand aiming with virtual right-stick camera nudges or head-locked shooting — projectiles and barrels MUST follow the true 6-DOF hand/foregrip vector while keeping the camera 100% decoupled (`camera_hijack_deg <= 2.0`). Strip camera recoil kick completely from the player's head (express recoil purely through 6-DOF weapon kick + haptics, **State 1** visual stability). Avoid tedious manual-only reload locks in fast arcade shooters without offering the quick-reload toggle.
- **Related Rules:** [combat.md](../../vr-controls-design/topics/combat.md), [crosshair.md](../../vr-controls-design/topics/crosshair.md), [body-zones.md](../../vr-controls-design/topics/body-zones.md)

## DESIGN-010: Stereoscopic PiP Sniper Scopes & Virtual Gunstock

- **Keywords:** sniper, scope, sniper scope, pip, picture-in-picture, magnification, zoom, optical zoom, binoculars, telemeter, optics, iron sights, virtual gunstock, cheek weld, smoothing, onward, contractors, ghosts of tabor
- **Benchmarks:** *Onward*, *Contractors*, *Ghosts of Tabor*
- **Core VR Pattern:** Render magnified optics as **true world-space Picture-in-Picture (PiP) lens surfaces** mounted inside the 3D scope tube (rendering the zoomed scene only inside the ocular lens while the surrounding peripheral view stays at natural 1× stereo scale — never flattening or zooming the full HMD FOV); activate a live-tunable **Virtual Gunstock** (shoulder-pivot dampening + micro-tremor low-pass smoothing when two-handed near cheek weld) so distant targets stay rock-steady without physical plastic stocks; keep eye-box relief generous so quick ADS feels crisp rather than blacking out on tiny head shifts.
- **When to Use:** Tactical shooters, military sims, stealth games, and open-world games featuring sniper rifles, binoculars, or high-magnification optics.
- **Flat-to-VR Pitfalls & Guardrails:** **Never** zoom the main HMD projection FOV to simulate ADS/sniper zoom (instant disorientation and eye strain; violates the 3-State Camera Law's zero-FOV-warp rule). If a flat engine cannot cheaply run a second PiP scope render pass, use a crisp world-space zoomed reticle card or scoped virtual projection attached strictly to the weapon lens rather than hijacking the player's stereo FOV. Keep virtual gunstock and aim-smoothing live-toggleable and dominant-eye aware.
- **Related Rules:** [combat.md](../../vr-controls-design/topics/combat.md), [crosshair.md](../../vr-controls-design/topics/crosshair.md)

## DESIGN-011: VR Archery Draw Anchor & Trajectory Assist

- **Keywords:** bow, archery, arrow, quiver, draw anchor, bowstring, cheek anchor, sight clearance, trajectory assist, the lab longbow, in death unchained
- **Benchmarks:** *The Lab: Longbow*, *In Death: Unchained*
- **Core VR Pattern:** Hold the bow in the off-hand and draw arrows automatically (or via over-shoulder quiver grab) with the dominant hand; anchor the draw smoothly near the cheek/jaw with subtle tension-ramping haptic clicks as draw length increases; keep bow grip/riser geometry clear of the sightline and allow slight natural bow canting; align arrow flight along the bow-hand-to-draw-hand vector (or bow-hand forward toggle for seated play) with configurable subtle trajectory/magnetism assist and an optional faint world-space arc preview for arcade pacing.
- **When to Use:** Fantasy RPGs, survival-hunting games, medieval action, or stealth games where bows or slingshots are primary weapons.
- **Flat-to-VR Pitfalls & Guardrails:** Inside-out headset tracking degrades when the draw hand touches the HMD faceplate — cap the virtual draw anchor slightly forward of the cheek and softly clamp tracking loss near the headset rim so arrows never snap wildly sideways on release. Always provide a quick-nock option (auto-nock when draw hand nears bowstring) and mirror handedness cleanly for left-handed archers.
- **Related Rules:** [combat.md](../../vr-controls-design/topics/combat.md), [crosshair.md](../../vr-controls-design/topics/crosshair.md), [body-zones.md](../../vr-controls-design/topics/body-zones.md)

## DESIGN-012: Physics-Gated Melee, Shields & Throw Assist

- **Keywords:** melee, sword, axe, blunt, shield, parry, block, throw, grenade, physics combat, weight, velocity gating, wrist waggle, boneworks, bonelab, blade and sorcery, asgard's wrath 2, walking dead saints and sinners
- **Benchmarks:** *Boneworks* / *Bonelab*, *Blade & Sorcery*, *Asgard's Wrath 2*, *The Walking Dead: Saints & Sinners*
- **Core VR Pattern:** Gate melee hits by **minimum swing velocity + arc travel + cooldown** (preventing trivial wrist-waggle exploits) while scaling impact weight, audio crunch, and crisp hit-stop/haptic thud to swing momentum; let shields block physically by orientation/position with directional impact rumble and clean stamina/stagger cues; add **predictive throw assist** (blending release velocity with subtle target-cone / look-plane guidance and configurable release angle) so grenades, knives, and physics props fly where players intuitively aim instead of dropping at their feet.
- **When to Use:** Melee action-RPGs, zombie/survival combat, medieval brawlers, or any game with thrown grenades, bottles, or physics props.
- **Flat-to-VR Pitfalls & Guardrails:** Never force heavy weapon lag to desync the player's actual hand severely without clear visual weight cues (mild spring-follow works well; extreme rubber-banding feels broken). Keep an ergonomic **button-attack / button-throw fallback** for seated or fatigued players, and ensure hit-flinch or parry knockback NEVER shakes or rolls the VR camera (**State 1** camera stability; deliver feedback through weapon recoil, haptics, and sparks). If flat finishers/executions lock camera orientation, escalate cleanly to **State 3 (world-locked 2D Cinema)** or decouple to a stand-beside 3D view.
- **Related Rules:** [combat.md](../../vr-controls-design/topics/combat.md), [consumables-throwables.md](../../vr-controls-design/topics/consumables-throwables.md), [camera-takeovers.md](../../vr-controls-design/topics/camera-takeovers.md)

## DESIGN-013: Retro Arcade FPS Ergonomics & Lightsaber Combat

- **Keywords:** retro fps, boomer shooter, arcade shooter, high speed, low latency, lightsaber, saber throw, force push, dual wield, doom 3, jedi knight, team beef
- **Benchmarks:** *Team Beef (Doom 3 / Jedi Knight II)*
- **Core VR Pattern:** Preserve the blazing tempo of classic flat-screen shooters by keeping weapon aiming ultra-responsive (zero artificial weight lag, instant 6-DOF point-and-shoot with optional laser sight / diegetic ammo counter on the weapon frame, instant button or quick-flick weapon wheel, and optional auto-reload); for iconic melee/force hybrids like *Jedi Knight*, combine direct 1:1 blade orientation for blaster-bolt deflection with an intuitive grip+swing **lightsaber throw** that arcs toward the aimed enemy and returns to the palm with a magnetic catch haptic pulse.
- **When to Use:** Fast-paced retro/boomer shooters, arcade action games, sci-fi melee-shooter hybrids, and high-mobility combat arenas where slow simulation reloads would ruin game tempo.
- **Flat-to-VR Pitfalls & Guardrails:** Never slow down an arcade shooter with mandatory multi-step manual magazine chores unless toggled on by the player — speed and responsiveness are the core identity. High running speed requires **State 2** live-adjustable/disableable dynamic comfort vignette and 100% stripped view-bob/sprint-FOV warp. Keep camera orientation completely free even during acrobatic jumps or third-person saber moves (use stand-beside 3D camera or brief State 3 2D Cinema only when an unavoidable forced-spin animation locks the camera).
- **Related Rules:** [combat.md](../../vr-controls-design/topics/combat.md), [crosshair.md](../../vr-controls-design/topics/crosshair.md), [defaults.md](../../vr-controls-design/topics/defaults.md)
