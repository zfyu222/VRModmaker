# Standard defaults

Apply the defaults relevant to the chosen camera, input and gameplay context, respecting existing
decisions. Tell the human what you set. They're live settings the human can change after trying
them; a cockpit, external view or cursor-driven game need not use character locomotion at all.

- **On-foot tracked controls (HL2-style Hybrid default: Smooth Walking + Jump-Only Teleport):**
  normal traversal uses smooth locomotion on the left stick, head-relative by default
  (controller-relative as an option), with stick click to sprint if that action exists. Use
  teleportation as **Jump-Only Teleport** (replaces/assists jumping, crossing gaps, and reaching
  ledges/platforms, with crouch-aware clearance for low spaces/vents and edge safety where
  applicable). **Do NOT add Full/Pure Teleport locomotion mode by default** — full/pure
  teleport-only traversal frequently introduces trigger/clipping bugs and breaks original
  flat-screen level and gameplay design; only add full/pure teleport if explicitly requested by the
  human owner for a specific game whose design permits it. If the engine can't cope with room-scale
  walking, turn it off explicitly rather than letting the camera and body drift apart.
- **Any teleport path (including Jump-Only Teleport) must honor collisions and symmetric trigger volumes (`S_before - S_after`, NEVER name-allowlist `EXIT`):**
  flat-screen games rely on trigger volumes for area culling/streaming (`SetActive(false)` on exterior
  when entering a room, restored only on `OnTriggerExit`), dynamic music/reverb zones, NPC dialogue
  zones, doorway switches, stair helpers, and story triggers. **Never** implement any VR teleport
  (Jump-Only or owner-requested full teleport) as a naive `controller.enabled = false; position = dest; controller.enabled = true;`
  warp that silently skips `OnTriggerExit` — and **never** gate `EXIT` behind an audio-only name
  allowlist (leaving NPC or area triggers stuck armed 180 m away!). Whenever teleporting:
  1. Complete an upfront trigger/volume audit and validate destination walkability and solid
     collision clearance (never clip through closed doors or into walls/void; apply crouch-aware
     clearance for low vents/ledges and edge safety where applicable).
  2. Snapshot ALL overlapping trigger volumes before (`S_before`) and after (`S_after`) teleporting:
     unconditionally emit **`Trigger Exit`** on every volume in **`S_before \ S_after`** (regardless
     of category — audio, NPC dialogue, stair, or story triggers — skipping only mod-owned helpers or
     volumes already reconciled by a dedicated volumetric containment reconciler), emit **`Trigger Enter`**
     on safe newly entered volumes (`S_after \ S_before`), and bridge crossed doorway/portal strips symmetrically.
  3. **Interaction distance invariant & cross-zone QA:** Never allow synthetic VR input hooks (e.g., `GetMouseButtonDown`
     dialogue advance) to fire on an NPC or interactable whose world distance exceeds its valid
     interaction radius (e.g. `> 12 m`) — auto-disarm any stale distant dialogue state, and prove
     zero leakage with cross-zone QA regression.
- **Artificial turn, where needed:** snap turn on the right stick, 30° default, adjustable
  (e.g. 15-90°), once per push, rotating the rig around the head. Smooth turn as an option with
  adjustable speed. **Always suppress raw flat-screen smooth look-stick input in every 3D VR state
  (including seated/anchored interactions)** so the game never sneaks fast smooth turning past VR
  Snap Turn. Decide separately what turns character facing; looking around need not
  steer a character, vehicle or external camera.
- **Decoupled-pitch interactable gaze sync:** When decoupled pitch (`VR_DecoupledPitch`) prevents
  HMD pitch from tilting the character body, still feed live HMD gaze (or hand aim) into the game's
  world interactable / look-at raycast so low or high objects (ground pickups, seated props, wall
  switches) highlight and activate naturally when looked at in VR.
- **Recentre and calibrate:** one button recentres and levels to gravity. Head height, forward
  offset and, for tracked hands, per-hand wrist angle are live settings. Expect several tries,
  which is why they must be live.
- **Player height, in an embodied view:** don't give every player the developer's eye height at
  the same scale, and don't lower the camera to a short player's real eye height either (the view
  ends up inside the character's body). Scale instead: multiply head-relative motion, eye
  separation and hand offsets by `reference_eye_height / player_eye_height`, so the floor sits
  where each player's body expects it and hands land in the same places on the character. Keep
  head placement offsets constant in game units, and scale body-zone offsets by the same factor.
  Measure standing eye height on recentre (standing space has the floor at 0); only a higher
  reading replaces the stored one, so a crouched recentre can't shrink the player, plus an
  explicit re-measure control. Clamp the factor (0.75-1.35 is a reasonable start). Leave
  speed-based gestures in physical units until a playtest says otherwise. Views that aren't
  embodied (diorama, external camera) keep a factor of 1.
- **Post effects:** switch off motion blur, depth of field and anything that warps the finished
  image (lens distortion, barrel or panini projection). Depth of field blurs whatever the eyes
  converge on; a warp moves each eye's scene away from its projection, which puts the whole world
  at the wrong depth. Check that "off" really removes each one, then check the image matches the
  camera ([test harness](../../vr-mod-test-harness/references/stereo-faults.md#the-image-matches-the-camera)).
- **HUD panels:** status panels head-locked below the line of sight, readable with a glance down
  and clear of where the player aims. **Never pop a large dark/black-bordered box in the center of
  the 3D VR view on a casual gameplay button (`B`), and keep wrist/status HUDs strictly diegetic
  (wrist-glance or opt-in) rather than permanently pasted over 3D gameplay.** Starting defaults at 1.2 m: the main status strip about 19°
  below straight ahead, a second panel about 27° below; both live settings. These defaults are for
  embodied views. External and tabletop views have their own HUD rule
  ([diorama](../archetypes/diorama.md)); in any view, ask the human early how the HUD and menus
  should appear rather than shipping a copy of the whole flat screen.
- **Crosshair:** where the head, the gameplay camera and the weapon can point different ways, it belongs
  where the weapon points, not fixed to the player's face ([crosshair](crosshair.md)).
- **Haptics:** a pulse confirms what the player can't see: a gesture or body-zone grab firing,
  a weapon firing, a hit taken or blocked. Bridge the game's own rumble output to the
  controllers where it has one, routed to the right hand, and add mod pulses for actions the mod
  invented. Expose intensity and an off switch as live settings. Check which haptic output the
  runtime binding exposes before planning on it.
- **Visible body in an embodied view:** hide obstructing head geometry; stop animations leaning
  the body into the view. Games without a visible body don't need skeletal hooks for this.
  Posture corrections fight game logic that reads the skeleton: squaring a torso the game turns
  toward its target can make its aim check fail, so a weapon fires once per burst. Bisect such
  regressions by switching each override off in turn, and stand the override down while the game
  needs its posture (ramp out on trigger press, back a couple of seconds after the last).
  Scaling a head bone to nearly nothing leaves a tiny head where neck-weighted vertices blend, so
  hide the mesh parts as well if the engine lets you. The player's real character can be built
  differently from a test character (outfit templates holding every variant, other part names):
  select parts by pattern, check the pattern offline against every player template, and confirm on
  a normal launch that parts were actually hidden.
- **Handedness:** support dominant-hand choice and independent movement/turn bindings. Don't
  blindly swap asymmetric equipment or device roles; test each interaction's intended mapping.
- **Menus:** a panel in front of the player, centred and fully visible, is a useful start. Choose
  hand pointing, gaze or existing controls to suit the input mode. **Never paste a flat 2D
  controller icon onto a distant 2D menu quad or revert to a flat 2D ray on radial wheels/comms** —
  render true 3D stereoscopic 6-DOF controllers and a 3D laser beam at the player's real hand poses
  intersecting the live 3D menu/overlay plane (and show 3D hands in empty-handed 3D gameplay when
  flat arms stay lowered, hiding each hand automatically while holding a 3D tool). Disable
  accidental framework debug-menu chords (`L3+R3`), strip flat-screen cinematic top/bottom black
  letterbox bars in 3D VR, keep `UI_FollowView=false` strictly in 2D Cinema (`true` in 3D VR), and
  when unmodified native button prompts appear, pair them with a sleek runtime **companion VR prompt
  badge** (zero permanent clutter; every `[Press X to Close]` label must match its real close key).
  A panel can end up off to one side or too big to see all at once: check menus with an eye snapshot, not just a log line.
  The button that opens a menu should close it. Gameplay habits land as menu navigation (triggers
  change tabs, the stick moves a cursor), so an accidental pause gets reported as a stuck game.
- **Controls card:** a panel listing the VR controls for the current context, toggled on a button
  the binding dump shows free. Players forget a mapping between sessions, and a new one more so.
- **In-headset quick settings & 3D spatial priority:** ship a compact 1-page live-writable
  in-headset settings panel (height, turn, vignette, handedness, grip tilt, 2D-cinema toggle,
  language) so players tune without removing the headset. Prefer true 3D world-space UI/rays over
  flat screen-space overlays where the engine supports them, and pair interactive hover/selection
  with visual highlight + a `15–25 ms` haptic tick (plus distinct rejection feedback on locked or
  out-of-range clicks) so aiming never feels like clicking air.
- **Cutscenes, passive traversal & Three-State VR Camera Law (Priority: Full 2D > 3D + Dynamic Vignette > Full 3D VR):**
  - **State 1 (Full 3D VR, no forced vignette):** free head-look without strong unanchored
    acceleration — including vehicles/platforms with a stable foreground visual reference (cockpit,
    dashboard, windshield/A-pillars, cabin, elevator cage, boat rail) at calm/moderate speed (do
    NOT force vignette; keep optional user override). Strip 100% of `CameraShake`, headbob, and
    idle/breathing/seated camera sway.
  - **State 2 (3D VR + Dynamic Comfort Vignette):** free head-look during stick movement/sprint or
    unanchored/high-acceleration/rough passive traversal (grappling hooks, ziplines, jump pads,
    free-fall/drops, slides/dashes, open-air high-speed/rough vehicles). Keep horizon strictly level
    (100% strip Roll, forced pitch-to-anchor, `CameraShake`, FOV warp) and drive a smooth continuous
    vignette from instantaneous linear/vertical acceleration and angular velocity (live-adjustable
    and disableable in quick settings).
  - **State 3 (Full 2D Cinema plane):** detect genuine forced/locked head orientation (prefer
    cinematic/look-lock state over guessing from camera distance) and switch to a world-locked
    stationary flat 2D plane when clean 3D decoupling (or stand-beside 3D view) is unavailable;
    apply `< 0.25 s` anti-flicker hysteresis against brief jolts/HUD toasts and release promptly
    when look-lock ends or control returns. Full rules: [camera takeovers](camera-takeovers.md).
- **Context changes & native button ownership:** walking, vehicles, menus and scripted sequences
  may need different input and camera policies. Release outgoing controls and prevent held inputs
  carrying into a new action. **Never mask or hijack a native button/trigger** (e.g., `LT` radio/brake,
  `A` confirm) in gameplay or world-interact guards unless the mod owns 100% of that button's native
  roles in that state — verify every input mask against the game's full native button table in
  `CONTROLS.md`. Test transitions as well as each mode in isolation. A respawn or level change can
  give the player a new character object: decide what carries over (held item, hand, calibration)
  rather than letting it reset by accident, and test it.
