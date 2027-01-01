# When the game takes the camera during play

Read this for an embodied view of a game that pulls its own camera away for finishers, get-ups,
grapples or lunges, or to let the player fly a free camera around a paused scene. Full cutscenes:
[defaults](defaults.md).

- **Stand the eyes beside the character.** When the game pulls its camera a few metres back for an animation (a get-up, a finisher, a
  ledge drop) and the view follows it, the player sees their body from outside with the hands
  floating. Stand the eyes beside the character at the learned standing eye height instead, keep
  the first-person heading, and return when the game gives control back.
- **Takeovers end when control returns, not when the camera does.** After a finisher, grapple or
  similar, the game hands movement back to the player before its camera glides back to the head,
  often by a second or two. Waiting for the camera leaves the player watching their character walk
  off before the view cuts onto it. Detect control back from the game's state if it exposes it, or
  from the character's root moving with the stick (e.g. 1.5 m/s or more within 30° of the stick's
  direction for 0.1 s), and keep the camera return as a fallback. Also check the stick's heading
  during a takeover: if it's read against the game's turned camera rather than the view, movement
  goes off in an unrelated direction.
- **Takeovers also end when the animation has settled.** With no stick push the game's camera can
  stay out for a long time, and the view waits on a character that has already stopped. Hand back
  once the character has moved and then stayed still: root, head and both hands all under about
  0.35 m/s for about 0.3 s. The root alone isn't enough, because it can stop while the arms work
  through the rest of the animation for seconds. Requiring movement first keeps a takeover that
  hasn't started from ending, and a new animation moving the character should hold again.
- **Not every camera excursion is a takeover.** Camera distance alone can't separate a lunging
  combo strike from a real takeover: the game's camera trails the lunge past the limit, the view
  holds, and the character ends up metres away from the player. If the game's animation state
  can't be read live, input history may separate them. After an unbroken chain of attacks (three,
  each within about 1.5 s, no parry or finisher input since), widen the limit (2.5 m against a 1 m
  limit) until the camera is back, and let the view ride with the character. Count the rule over
  every recorded takeover before trusting it, and ask the human about comfort, because the view
  now travels with the lunge.
- **Free-camera viewer:** where the game has a pause or photo mode, the mod can fly the eyes around
  the frozen scene. A button can also let the game run under that free camera with a neutral pad,
  so an animation plays out with sound. End it with the settle rule above, a short limit if nothing
  moves (3 s) and a cap (10 s). A play that runs its course goes back to the game rather than
  freezing; only the player's own press freezes it. Controls still held at the end wait for their
  release.
- **Three-State VR Camera & Comfort Law (Priority: Full 2D > 3D + Dynamic Vignette > Full 3D VR):**
  1. **State 1 — Full 3D VR (1:1 6-DOF, no forced vignette):**
     - Applies whenever head orientation is free AND there is no strong unanchored passive
       acceleration — **including vehicles and platforms with a stable foreground visual reference
       frame (cockpit, dashboard, windshield/A-pillars, cabin, elevator/lift cage, boat rail)
       moving at calm/moderate speed** (the stationary frame acts as a natural anti-nausea anchor,
       so do NOT force vignette; keep an optional user override).
     - **Zero game-driven camera motion:** 100% strip `CameraShake`, headbob, skeletal head-bone
       idle/breathing/seated sway, hit/headache wobble, and ambient pitch/yaw/roll/XYZ
       micro-oscillations at both engine source and stereo camera boundary (only real 6-DOF HMD
       motion and explicit player locomotion/turns may move the eyes).
  2. **State 2 — 3D VR + Dynamic Comfort Vignette (Free head-look + unanchored or high-accel/high-speed motion):**
     - Applies when head orientation stays free (NOT forcibly locked/rotated by the game), but the
       player undergoes artificial locomotion or **unanchored / high-acceleration / rough passive
       traversal**: stick smooth movement/sprint, **grappling hooks, ziplines, jump pads,
       free-fall/drops, slides/dashes, or open-air high-speed vehicles / sharp drifts / heavy
       bumps**.
     - **Still 100% strip game Roll, forced pitch-to-anchor, `CameraShake`, and FOV warp** —
       horizon stays strictly level; only real 6-DOF HMD motion controls view orientation.
     - **Continuous gradient vignette:** scale smoothly with instantaneous linear/vertical
       acceleration and angular velocity (smooth fade-in/out, no abrupt pop), live-adjustable and
       disableable in the in-headset quick settings panel.
     - **Grappling hooks / ziplines / passive traversal tools:** use 6-DOF hand-aim targeting with
       clear anchor highlight + haptic confirmation (plus button fallback). Hold State 2 during
       flight/swing; optionally offer Blink-Grapple where game design permits (must obey full
       collision + unconditional `S_before \ S_after` trigger-exit symmetry). Only transition to
       State 3 if a post-grapple animation (e.g., locked-look ledge mantle/finisher) genuinely
       locks camera orientation, releasing back to 3D immediately when control resumes.
  3. **State 3 — Full 2D (World-locked stationary flat 2D Cinema plane):**
     - Applies ONLY when the game genuinely forces or locks head orientation/rotation (cutscenes,
       locked-look climbs/mantles/finishers/get-ups/falls, forced roll, post-load camera flyovers)
       and clean 3D decoupling (or stand-beside 3D spectator view) is unavailable.
     - Keep strictly world-locked (never blocked by subtitles/dialogue): disable view-following
       AND game-pitch UI coupling (e.g., UEVR `UI_FollowView=false`,
       `VR_DecoupledPitchUIAdjust=false`, `UI_OverlayType=0`) AND freeze HMD rotation into the 2D
       rendered camera so neither the screen quad nor the image inside it follows head movement or
       wobbles with game pitch.
     - **Anti-flicker hysteresis & prompt release:** read live look-lock / blend / animation signals
       (e.g., `ViewBlocked`, `IsLookInputIgnored`, active camera blend/anim, locked look bounds,
       forced roll) rather than blanketing broad posture contexts; ignore brief transient jolts
       (`< 0.25 s`) and corner HUD toasts so 3D VR never flickers into 2D; release promptly back
       to 3D as soon as look-lock ends or player control returns (never wait for camera glide-back).
