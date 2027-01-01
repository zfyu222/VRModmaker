---
name: vr-mod-test-harness
description: Build and use a VR mod test harness with eye-image checks, scripted inputs, gameplay observations and short verdicts. Use for rendering and GPU/AA compatibility, stereo visibility/history, performance comparisons and workaround reviews, or reproducing control issues without a human in the headset.
---

# VR mod test harness

The human is the slowest part of the loop. Before asking them to put the headset on, check
whether you can see, play or measure it yourself. Their headset time is for feel and fun.

## Verdicts, not pixels

Every image or log you read stays in your context and is paid for again on every later request.
So every check prints a verdict first, and you open the evidence only when it isn't a PASS. Look at
the preview a script writes on failure, not the full-size capture. When you hand a check to a worker
or sub-agent, ask for the verdict lines and file paths back, not the evidence.

| Question | Script |
|---|---|
| Is this a real stereo view of the game? | `frame_check.py` |
| Does each eye follow the head, or is it a stale image? | `eye_freshness.py` |
| Is each eye the right way up? | `upright_check.py` |
| Did something vanish, darken or change on screen? | `tile_change.py` |
| Does one eye flicker? | `eye_flicker.py`, on a both-eye recording |
| Did the scripted run do what it should? | `check_expect.py` |
| What happened around this event? | `trace_query.py`, never the whole trace |
| Is this change faster? | `ab_judge.py`, on interleaved windows |

They're in `scripts/`, and end the same way: `VERDICT PASS` exits 0, `VERDICT FAIL` 1, and
`VERDICT INCONCLUSIVE` or `ERROR` 2. Treat 2 as "not checked", never as a pass or a fail.
Thresholds are starting defaults; calibrate them on known-good and known-bad captures of your own.
Run them from the repo root with the venv's Python. They need numpy and Pillow, which the kit's setup
installs:

```
python -m pip install -r .agents/skills/vr-mod-test-harness/scripts/requirements.txt
```

## See

Check two sources: the mod's own per-eye snapshots, which don't disturb the game's window focus, and
the headset mirror, which shows what reached the headset. How to capture both, and stronger checks:
[eye-images.md](references/eye-images.md).

Any new or changed render path needs all three of these. Start each from a fresh launch: after a live
switch, the old path's last image stays in the target and passes.

1. **A real stereo view.** Neither eye is blank or a known-bad screen (`--reject`: save one capture of
   the runtime's Waiting or loading screen), the left eye matches a golden capture from the same
   scripted pose (`--ref`), and the pair has depth: not mono copies, not a flat panel. With one image,
   or neither `--reject` nor `--ref`, the best it can say is INCONCLUSIVE. It can't tell swapped eyes
   unless you give it `--near` and `--far` boxes.

   ```
   python .agents/skills/vr-mod-test-harness/scripts/frame_check.py left.png right.png --reject waiting.png --ref golden_left.png
   ```

2. **Both eyes follow the head.** An eye that stopped rendering keeps its last image, and that passes
   every still check. Take two captures while a scripted head path holds still (the noise control) and
   two while it sways or yaws, from the snapshots and from the mirror.

   ```
   python .agents/skills/vr-mod-test-harness/scripts/eye_freshness.py --hold hold1.png hold2.png --move move1.png move2.png
   ```

3. **Both eyes are upright.** Render textures can be stored bottom-up, and a flipped pair is still a
   valid stereo pair. Compare each mirror eye with the mod's snapshot from the same moment.

   ```
   python .agents/skills/vr-mod-test-harness/scripts/upright_check.py mirror.png left_snapshot.png --half left
   ```

How to read the results:

- **Look, don't count.** A mod can report thousands of submitted stereo pairs with zero failures
  while the headset shows the runtime's waiting screen. Only an image settles it. Read the runtime's
  client log for errors every run.
- **A fallback can pass.** If the mod falls back to a flat panel or mono view when stereo stops,
  "frames submitted" keeps climbing. Run checkers should require the primary path (real stereo pairs
  from the stereo producer) and fail on any stop or fallback line. Prove each checker on a known-bad
  run before trusting its PASS.
- **Never wave off a FAIL** ("the headset's asymmetric view probably explains it"): either fix the
  check, with a test, or write the reason in the run log before building on the result.
- **A passing check is not a passing image.** Stereo and hook checks say nothing about overlays,
  shadows, glows or dark bands that don't sit on their surface or that follow the head. When you
  open an eye snapshot, look for exactly those, and treat "my captures don't show it" as a gap in
  the capture (wrong moment, fake eyes too narrow) until proven otherwise.

## Play

A test driver feeds scripted controller actions and poses in at the VR backend boundary, through
the same applicable recognizers and integration routes as real controllers. Contract and
melee, puzzle and vehicle examples:
[references/test-driver.md](references/test-driver.md).

Use it to reproduce every reported control issue before fixing it. "Sideways dodges go forward"
becomes a direction/view-heading test measuring displacement; "the lever doesn't operate"
becomes a selected-target interaction test measuring puzzle state. Use poses to test recognizers,
action inputs to test mapping, and game observations to test outcomes. A requested input is
never proof the game performed it. Keep the failing scenario as a regression after fixing it
(check that removing the fix fails it). Write the pass condition as an `expect` list and judge
each run with it, so a run reads as a few PASS/FAIL lines and the trace is only opened when
something fails:

```
python .agents/skills/vr-mod-test-harness/scripts/check_expect.py scenario.json run.metrics.json
```

**Let a model play the real game.** For getting somewhere in the real game (past the intro, into
a later area) and making a save there, freeze the game between turns and let a vision model pick
the inputs from a window grab: play becomes turn-based, so a slow model still reacts in time.
Loop, prompting, reflexes for timed prompts, and judging save progress:
[references/player-sim.md](references/player-sim.md).

**Replay recorded traces through the production rules.** When a playtest says a gesture "stopped
working", feed the human's recorded traces through the same recognizer code the mod runs,
offline, and count outcomes per motion: which were rejected, and by which gate. Retune, then
replay every recorded session before a live run, with a flag to switch each change off, so a fix
for one complaint is shown not to break earlier ones (intentional swings counted rise, incidental
motions counted stay at zero). It needs the recognizer built as a library the replay tool can
link, and traces carrying every input the recognizer reads.

The same works for any rule that decides from recorded inputs: camera holds, held-item state,
pause timing. Prove the replay first: with the new rule off, it should reproduce what the run
logged. Then count the rule over every recorded run, and cut the frames around the complaint into
a small fixture for a regression test.

**The test scene is not the real game.** A direct test launch can use a different character, level
or asset set from a normal launch, so a check can pass there while the feature does nothing for
players. Have each feature log what it changed (parts written, not just "ran"), make every refusal
name the field that failed, and have the run report flag a feature that ran with zero effect on a
normal launch. Two mechanisms for one job hide this: while one half works, nobody notices the
other never applied. A hook proven in one scene type can miss in another (a per-level object
that bypasses the class you hooked), and co-installing another mod or a mod framework can change
which callbacks reach yours. Rerun the outcome checks in each scene type the mod supports, and
again whenever another mod is installed alongside.

**Check the outcome, not the label.** A check that reads a state ("held in the right hand") passes
while the result is wrong (the weapon tens of degrees off). Assert what the player would see. When
a fault turns up, reread the numbers in the last passing checks: it's often already there, in a
column nobody asserted.

**A probe that skips a stage can't find its bugs.** Scripted input that enters below the mod's
per-frame controller update, aims at a screen pixel instead of casting a ray, or keeps the head still
passes while the human fails. How to feed it in:
[take the real path](references/test-driver.md#take-the-real-path). When scripts pass and the human
still fails, record the human's own session press by press
([playtest loop](../vr-feedback-loop/SKILL.md)) rather than writing another script.

## Measure and record

- **Trace**: a fixed-rate JSON-lines log of the player, the game's view of the player, and every
  decision the mod made. Fields: [references/trace.md](references/trace.md).
- **Session summary script**: boils a trace down to one page (requested versus observed actions,
  context changes, gesture outcomes, warnings and relevant capability metrics). Offset/drift
  measurements apply only where tracked body/camera alignment is meaningful. Read it after
  every run; human feedback still decides feel and comfort.
- **Query, don't read.** A trace runs to megabytes per minute. Use `trace_query.py` with
  `--count` for what's in it, then `--around <event> --window 1 --fields t,<path>,... --every 3`
  for the few seconds that matter. Output is tab-separated and capped at 50 rows:
  `python .agents/skills/vr-mod-test-harness/scripts/trace_query.py trace.jsonl --count`.
- **Run report against known states**: a script that reads any run's mod log (the agent's or a
  playtest's) and lists the game states, refusal and error codes, fallbacks, stops, recoveries and
  hangs it saw, marking anything missing from a versioned known-states table as `NEW`. A strict
  mode exits non-zero on a `NEW` item or a verdict (stereo stopped for good, a hang); a learn mode
  adds a run's states once a human has looked. Seed it from every old log: that alone tends to turn
  up faults nobody reported.
- **Hang watchdog**: when no frame is presented for ~10 s, the mod writes one thread-stack dump.
  It is one per process, so a stall at startup can use it up; the launcher should also detect a
  hang (status lines stop, window not responding) and take stacks itself.
- **Benchmark**: PresentMon (pinned version) at a fixed checkpoint, with a mode switch that
  isolates costs (tracking only / copy only / full submit). Reject captures taken in menus, pause
  or cutscenes. Per-frame costs hiding in setup code (like re-validating the graphics adapter
  every frame) show up here long before anyone notices them in play.

## Real-runtime graphics & thread-safety gate (D3D11 / OpenXR)

Lightweight headset-free simulators (`xr-sim`) run synchronously and do **not** spin an asynchronous
compositor thread like real PCVR runtimes (VDXR, SteamVR, Oculus/Meta Link). A mod can pass
`xr-sim` / `xr-tape` 18/18 and still crash in seconds inside the GPU driver (`nvwgf2um.dll`, etc.)
on a real headset if the graphics device contract is violated.

Every OpenXR native bridge **must** pass these four guards before human headset handoff:

1. **Automated graphics contract gate (`vrmod.py verify-graphics <xr_bridge.log>`).**
   - Log the game device's `ID3D11Device::GetCreationFlags()` (specifically `D3D11_CREATE_DEVICE_SINGLETHREADED`),
     the OpenXR-bound device's flags and `ID3D10Multithread`/`ID3D11Multithread` `GetMultithreadProtected()`
     before/after `SetMultithreadProtected(TRUE)`, `xrGetD3D11GraphicsRequirementsKHR` `adapterLuid` match,
     swapchain `CreateRenderTargetView` `HRESULT`s, and `First frame submitted successfully`.
   - **Never bind a `SINGLETHREADED` game `ID3D11Device` directly to `xrCreateSession`** (common in Unity 5.x).
     Keep the game's single-threaded device strictly isolated on its render thread (copy-only, zero pipeline
     state mutation) and create a dedicated multithreaded `xrDevice` (`SINGLETHREADED=0`, `MultithreadProtected=1`)
     on the same `IDXGIAdapter` bridged via `D3D11_RESOURCE_MISC_SHARED_KEYEDMUTEX` (`IDXGIKeyedMutex`).
   - Cache per-eye `ID3D11ShaderResourceView`s instead of calling `CreateShaderResourceView` / `Release`
     every frame (eliminating per-frame driver churn and dependency-tracker hazards).
   - **Typeless OpenXR swapchain sRGB parity (anti-double-gamma):** Real PCVR runtimes (VDXR,
     SteamVR, Oculus) allocate swapchain `ID3D11Texture2D` images as `*_TYPELESS` (`fmt=27`/`90`)
     while the `ID3D11RenderTargetView` is typed `*_UNORM_SRGB` (`fmt=29`/`91`). Always derive
     `dstIsSrgb` from **`dstRtv->GetDesc().Format`** (NEVER `dstTex->GetDesc().Format`), and log
     `Blitter SRV/RTV format pairing` so `verify-graphics` enforces `srgb_blit_parity` (preventing
     catastrophic double-gamma dark posterization that `xr-sim`'s typed `fmt=29` textures hide).
   - Run `vrmod.py verify-graphics <bridge_log> --require-api d3d11 --strict-real-runtime` and require **`VERDICT PASS` (exit 0)**.
   - Run `vrmod.py verify-gamma <vr_eye.png> <flat_ref.png>` comparing a VR eye capture against a matched flat-screen desktop capture (`gamma_eff` in `0.72..1.45`, dark shadow lift `<= 1.90x`) so double-gamma dark posterization or crushed blacks fail automatically without a headset.
2. **Env-gated D3D11 Debug Layer (`<MOD>_D3D11_DEBUG=1`).**
   - When Windows `D3D11 SDK Layers` (`d3d11_1sdklayers.dll`, checked by `vrmod.py doctor`) are installed,
     support an env-gated test flag that adds `D3D11_CREATE_DEVICE_DEBUG` on the OpenXR device and flushes
     `ID3D11InfoQueue` errors/corruptions into `xr_bridge.log`. Any `D3D11 ERROR` or `D3D11 CORRUPTION`
     fails `verify-graphics` immediately. Keep 100% disabled in normal player launches.
3. **Env-gated background concurrency probe (`<MOD>_XR_CONCURRENCY_PROBE=1`).**
   - To make `xr-sim` catch thread-safety races that only happen on VDXR/SteamVR, support an env-gated
     test-only probe thread that periodically queries/reads the OpenXR-bound `xrDevice` / shared surface
     concurrently with rendering. If a single-threaded or unprotected device is ever passed, it faults
     immediately in automated QA rather than on the user's headset.
4. **Realistic resolution & 32-bit VAS headroom check.**
   - For `x86` targets (or heavy deferred renderers), run at least one automated pass at realistic modern
     headset resolution (e.g., `3072x3264` per eye for Quest 3 VDXR Ultra/Godlike) and log free virtual
     address space / working set so 32-bit OOM or high-res stalls are caught before headset handoff.

## Locomotion vector, eye-height & menu-action gates (`vrmod.py verify-controls`)

Scalar distance ("player moved > 1 m") and upright stereo captures ("eyes are not blank") do **not**
catch 90°-rotated body-locked walking or a camera floating 2 m near the ceiling. Every VR mod with
player locomotion or custom VR UI **must** pass these four checks before human headset handoff:

1. **Multi-heading locomotion vector check (`vrmod.py verify-controls <controls.jsonl>`).**
   - Emit `cam_fwd` (`[fx, fz]` world-space horizontal camera forward), `cam_pos` (`[cx, cy, cz]`
     actual VR camera world position), `cam_y`, and `orig_cam_y` (expected flat-screen camera world
     Y = `player_pos.y + orig_local_y`) in every `controls.jsonl` tick.
   - Test walking forward (`stick = (0, +1)`) at the initial heading **AND again after turning
     `>= 90°`** (via Snap/Smooth Turn and/or head rotation), AND test **pure in-place turning**
     while standing off-center (`hmd_xz >= 0.15 m`, e.g., `(0.35, 0.25)`) across multiple turns. Run
     `vrmod.py verify-controls <controls.jsonl> --require-offcenter-turn` and require **`VERDICT PASS` (exit 0)**:
     displacement vector must align with expected heading (`dot >= 0.90`, heading spread `>= 45°`) AND
     off-center stationary turns must have zero camera swing (`excess head XZ shift <= 0.08 m`, catching
     broken yaw-pivot offset math that origin-only tests completely hide).
2. **Original flat-screen eye-height baseline + runtime startup-transient check.**
   - Capture the original flat-screen camera's local Y offset at boot **before** VR overrides camera
     transforms; never hardcode an arbitrary `1.60 m` offset above a mid-body character capsule.
   - `verify-controls` asserts settled standing `|cam_y - orig_cam_y| <= 0.15 m`.
   - Also test **runtime startup-transient resilience**: wait for `FOCUSED` + stable consecutive HMD
     frames before locking the Y baseline, and auto-recalibrate if a real runtime (VDXR / Oculus /
     SteamVR) emits a frame-1 tracking jump (e.g. `-1.5 m -> 0.0 m`) within the first ~120 frames.
3. **Interactive VR menu button outcomes (no "open/close only" tests).**
   - Never count a custom VR menu or settings board as tested just because `menu_open` toggled
     `true -> false`. Automated E2E must click each actionable button family (Recentre, Post-FX
     toggles, comfort/height toggles) and assert the underlying game/mod state actually changed.
4. **Engine-specific static camera-lookup audit (Unity `Camera.main == null` trap).**
   - When a Unity VR mod disables `mainCam.enabled = false` to drive same-frame manual `Camera.Render()`,
     Unity returns `null` from `Camera.main`. Ban all post-boot `Camera.main` calls across gameplay,
     locomotion, and VR UI code — always pass/cache the live active VR `Camera` reference.
5. **Physical held-prop & ergonomic hand-pose visual verification (no empty-hand miming, no flat-spatula hands).**
   - Whenever a mod renders tracked hands on OpenXR `grip/pose`, visually inspect a close-up mirror
     capture of both hands in natural resting pose and holding a prop: verify **thumbs sit on TOP (`+Y`),
     palms face INWARD toward each other (vertical handshake grip matching Quest Touch / Index / Pico),
     fingers naturally curve around the controller grip**, and wrist-mounted artifacts sit on the
     rotated real wrist rather than the thumb edge.
   - Whenever a mod replaces 1-click flat pickup/eating with physical VR grabbing, automated E2E must
     assert that while held, an **active, enabled, non-static-batched `MeshRenderer` (`isPartOfStaticBatch == false`)**
     sits at the holding hand's palm (`bounds.center` within `~0.15 m`) and actually moved away from
     its resting spot — AND visually inspect an eye capture of the hand holding the prop. If a prop
     family cannot lift a real visible mesh, fall back cleanly to 1-click interaction instead of
     miming with an empty hand.
6. **Left/right hand parity & body-pocket input-priority check.**
   - Whenever body-attached pockets/holsters/folders share `Grip` with world grabbing, automated E2E
     must test **both** hands (especially the off-hand positioned in front of the chest) pointing at
     a world collectible and pressing `Grip` — asserting that the world object is grabbed and the
     body pocket/panel does **not** steal input.
7. **NPC trigger & world-space text/scrim visibility audit.**
   - Automated E2E must verify NPCs whose triggers use hover/mouse events (broken when `Main Camera.enabled == false`)
     actually start and advance dialogue in VR, and that any VR backdrop scrim added behind floating
     text is placed **unparented in world space** strictly behind `renderer.bounds.center` along the
     camera ray (`scrimDist > txtDist`) rather than parented in local space (where negative/flipped
     `lossyScale` on game `TextMesh`es puts the scrim in front of the text or causes Z-fighting).
     Visually inspect a live NPC dialogue mirror capture.
8. **Key progression-item 100% full-instance sweep, trigger-collider audit & tremor-jitter test.**
   - Never assume every instance in a key progression collectible family (e.g., all 8 ticket pieces,
     keycards, or quest switches — any critical family with `< 30` instances) shares the same collider
     setup: some instances disable their solid `MeshCollider` and rely solely on an `isTrigger=True`
     capsule (skipped by `QueryTriggerInteraction.Ignore`) or sit 5 mm flush against a counter.
   - Audit and E2E-test **100% of instances** (zero sampling) for focus + first-press grab, AND inject
     realistic **`±1.5°` hand squeeze-tremor jitter** into E2E grab scenarios so brittle 1-frame
     rising-edge grabs fail immediately unless backed by a brief grip-intent / focus grace window
     (`~0.15–0.22 s`).
9. **Teleport `S_before \ S_after` exit-leak check, distance invariant & continuous cross-zone playthrough.**
   - **Any** VR teleport path (including default HL2-style **Jump-Only Teleport** and any
     owner-requested full teleport) MUST validate collision/walkable clearance (no bare-coordinate
     teleport), compute the physical trigger-volume set difference (`S_before \ S_after`), and
     unconditionally emit `Trigger Exit` on **every** left trigger family (area-culling/streaming,
     audio/reverb, NPC dialogue zones, stairs, doors — NEVER filter `EXIT` with an audio-only name
     allowlist) plus symmetric doorway/portal bridging, backed by a **distance invariant guard**
     refusing synthetic input injection to any NPC/interactable outside valid interaction range
     (e.g. `> 12 m`).
   - **Exit-Leak Check**: For every trigger class in the scene (area culling, BGM/reverb, NPC dialogue,
     switches), E2E must enter the volume, **teleport out**, and assert the exited FSM/audio/visibility
     returned 100% to idle (no vanished exterior map, no stacked/overlapping BGM tracks, no remotely
     armed NPCs).
   - **Continuous Cross-Zone Playthrough**: Beyond isolated single-feature E2E cases, run at least
     one continuous multi-zone traversal scenario (interact in Zone A → teleport into Zone B trigger →
     teleport to Zone C and press interact → check from an overlook) asserting zero cross-zone state
     leakage (exterior renderer count intact, zero remote dialogue misfire, clean single-zone BGM)
     plus visually inspecting the overlook capture.

## Mandatory pre-QA design-compliance & code quality review gate

**Never run final QA straight after an Engineer's self-report.** Automated harness passes can still
hide unimplemented or faked core features (for example, nudging a virtual right-stick instead of
implementing true 6-DOF hand-held weapon transforms and decoupled shot rays, or rendering hardcoded
placeholder HP/Ammo on a custom forearm HUD).

Before `VR QA & Verifier` runs, a **fresh, strictly read-only `VR Implementation & Design-Compliance Reviewer`**
SubAgent MUST inspect the actual `games/<slug>/mod/` source code directly against `VR_DESIGN.md`,
`CONTROLS.md`, and `DECISIONS.md`:

1. **Part A — Design-to-Code Compliance Audit (Requirements Traceability):**
   - Walk every core VR pillar in `VR_DESIGN.md` & `CONTROLS.md` (stereo/HUD, true 6-DOF weapon/hand
     decoupling & barrel/blade ray aim, physical melee/gestures, custom VR UI & live engine memory
     bindings, comfort/takeover protection, bilingual UI when applicable).
   - **Ban silent downgrades & fake stand-ins:** Any promised feature that is unimplemented, stubbed,
     hardcoded, or silently deferred to "later" without proven `[STATIC-RE]`/`[LIVE]` 3-attempt
     engine-impossibility evidence logged as a formal Stall Report in `DECISIONS.md` MUST return
     **`INCOMPLETE`** and send the Engineer back to continue implementing.
2. **Part B — Implementation Code Quality & Safety Review:**
   - Audit hook/ABI safety, register/pipeline state save-restore, D3D/OpenXR resource lifetimes and
     thread safety, coordinate/camera math rigor, live config reversibility, release-to-rearm input
     invariants, and dormant-env QA hygiene.
   - Any must-fix safety or quality defect returns **`REVISE`** and loops back to the Engineer (max 3 rounds).
3. **Gate Rule:** Only after the Reviewer returns **`APPROVED`** on **BOTH** Part A and Part B may
   the Orchestrator dispatch `VR QA & Verifier`.

## Full-scene asset sweep, 6-DOF decoupling, adversarial QA separation & env-gated GM primitives

- **Separate GM primitives from QA test authoring (Adversarial QA).**
  Do **not** let the implementing `VR Mod Engineer` be the sole author of acceptance test cases:
  engineers unconsciously write happy-path scenarios around their own assumptions (right-hand only,
  origin-only turning, 1 proximity NPC, or head-locked weapon shooting). Instead:
  - The **`VR Mod Engineer`** implements the mod and exposes neutral env-gated GM/test primitives
    (`warp`, set head/hand pose & inputs, inject startup tracking transient, dump `scene_audit.json`,
    capture eye/mirror PNGs) strictly gated behind `<MOD>_TEST_SCENARIO=...` and 100% dormant in normal launches.
  - The independent **`VR QA & Verifier`** (only after the pre-QA Implementation Reviewer returns `APPROVED`)
    generates and runs the adversarial matrix against `VR_DESIGN.md` + `scene_audit.json` and gates handoff on
    `vrmod.py verify-scene-audit <scene_audit.json> --e2e <e2e_results.json> --require-visual-captures [--require-6dof-decoupling]`.
- **True 6-DOF weapon/hand decoupling test (`--require-6dof-decoupling`):**
  Whenever `VR_DESIGN.md` specifies 6-DOF tracked weapons or handheld tools, QA MUST run an off-axis
  head-vs-hand decoupling scenario (head held at `0°`, dominant hand aimed off-axis by `>= 25°`, e.g.,
  `+40°`) and record `weapon_decoupling` in `scene_audit.json`:
  - `viewmodel_follows_hand == true` (visually verified in capture — rendered weapon moves/rotates with the hand, not stuck to the HMD)
  - `shot_follows_hand_ray == true` and `shot_hand_dot >= 0.95`
  - `camera_hijack_deg <= 2.0` and `fake_stick_aim_used == false` (bans virtual right-stick/camera-nudge hacks pretending to be 6-DOF aiming)
  - `hud_live_memory_bound == true` when custom VR HUD vitals are declared (bans hardcoded placeholder HP/Ammo).
- **Sweep every asset family & trigger class — never sample blindly (`scene_audit.json`).**
  - **Collectibles / interactables sweep**: audit every interactable family for `isPartOfStaticBatch`
    and pivot offset (`> 0.25 m`); any family claiming physical VR grab must pass live visual-hold
    verification (`proxy_supported=true`, `visual_hold_passed=true`) or cleanly fall back to 1-click.
  - **Trigger-mechanism coverage**: group all NPCs/interactables by underlying trigger mechanism
    (e.g., `proximity_trigger`, `mouse_over` / `OnMouseOver`, `collider_click`, `choice_ui`, `wall_button`)
    and test **at least one passing representative of EVERY trigger class**.
  - **Input symmetry & body-zone overlap conflicts**: verify every dual-hand action on **both** left
    and right controllers, and test every body pocket/holster sharing a button with world grabbing
    while overlapping the pocket zone aimed at a world target (asserting world target wins).
  - **Render-level assertions + 5-category mandatory visual capture audit**: assert actual rendered
    geometry (non-static held mesh at palm, floating text `frontDot > 0`, `rightDot > 0`, `scrimDist > txtDist`)
    and visually inspect 5 key captures (`opening_view`, `held_prop_left`/`held_prop_right`,
    `npc_or_dialogue`, `vr_menu`, `special_fx_or_finale`, marking genuinely inapplicable ones `"n/a"`).
- **Keep GM hooks strictly gated and inert in normal play.** Activate GM helpers ONLY when an
  explicit test environment variable is set (e.g. `<MOD>_TEST_SCENARIO=full_e2e`). Never bind
  always-on GM hotkeys in normal player sessions, and confirm normal launches keep GM dormant.
- **Smoke-test the player entry script (`launch_vr.ps1`/`.cmd`/`.bat`), not only the inner binary.**
  Wrap PowerShell pipeline filters in `@(...)` before indexing (`[0]`) so single-match results never unwrap to a scalar string.
- **Real VR menu pointer & click (never bypass via internal functions):** Menus must render a visible
  VR controller/laser beam + cursor reticle, and QA must click Start/Continue with the live VR ray +
  Trigger (visually verifying the pointer in the menu capture).
- **Monitor ALL forced camera takeovers from frame 1:** Never skip opening or scripted camera
  animations; assert zero premature raw-3D frames across post-load gaps and forced-camera takeovers
  until free-look genuinely stabilizes.
- **Unskipped real-input opening playthrough smoke (first 2–3 real beats):** Never rely solely on
  synthetic state overrides (`apply_state_override`). Drive at least one continuous unskipped
  opening run with real inputs (`MainMenu -> NewGame -> first interact/pickup -> first native
  dialogue/button prompt -> free walk`), capturing and visually inspecting a real eye PNG **at
  every state transition** (catching transitional letterbox bars, gaze-interact softlocks, seated
  smooth-turn leaks, and swallowed native buttons before headset handoff).
- **Mid/late-game representative scene-warp smoke (2–3 slices):** Don't rely solely on prologue
  eye captures — whenever the engine supports map/level warp (`Open <Map>` / `LoadScene`) or an
  isolated QA save slot, verify **2–3 representative mid/late-game slices** (e.g., vehicle/cockpit,
  dark interior lighting, late tool/combat) with real eye captures.
- **Frame-time & hook-overhead budget gate:** Log mod Game-Thread hook `p50/p95/p99` µs,
  Render-Thread overlay µs, and steady-state per-frame GPU/RTV allocations; gate on GT hook
  **`p95 < 0.5 ms`** and **zero steady-state per-frame RTV/SRV/texture churn** to prevent VR
  reprojection judder.
- **Cross-Game Top-10 VR Pitfalls (Gate #6 & QA fast check):**
  1. Unfocused-window UI click drop (dispatch focus-independent delegates, not focus-gated mouse clicks).
  2. Unfocused-window render throttle/mute (`t.IdleWhenNotForeground=0` + background audio).
  3. **Three-State VR Camera & Comfort Law (Priority: Full 2D > 3D + Dynamic Vignette > Full 3D VR):**
     - **State 3 (Full 2D):** genuine forced/locked head orientation -> **world-locked stationary
       flat 2D plane** (`UI_FollowView=false`, `VR_DecoupledPitchUIAdjust=false`, `0.000°` `xr-tape`
       quad drift & zero HMD pan inside 2D), with `< 0.25 s` anti-flicker hysteresis (ignoring brief
       jolts & HUD corner toasts) and prompt release when look-lock ends or control returns.
     - **State 2 (3D + Dynamic Vignette):** free head-look + stick locomotion or unanchored/high-accel
       passive traversal (grappling hooks, ziplines, jump pads, drops, slides, open-air high-speed/rough
       vehicles) -> 100% strip game Roll, forced pitch-to-anchor, `CameraShake`, and FOV warp +
       continuous acceleration/angular-velocity vignette (smooth fade, live-adjustable/disableable;
       optional Blink-Grapple must obey collision & `S_before \ S_after` exit symmetry).
     - **State 1 (Full 3D VR):** free head-look & calm motion (including vehicles/platforms with
       stable cockpit/cabin/elevator/boat-rail visual reference) -> no forced vignette and zero
       game-driven camera shake/headbob/skeletal breathing sway (`< 0.05°` rot & `< 0.2 cm` XYZ base
       drift while still).
  4. First-person helmet/body near-clipping under stereo IPD.
  5. Dark-interior headlamp/flare glare blowout (clamp intensity & offset forward).
  6. Missing hover highlight / `15–25 ms` haptic tick ("clicking air"), pasting a flat 2D
     controller sticker on menus/radial overlays, invisible empty hands in 3D gameplay, permanent
     black-box HUDs / 3D letterbox bars / accidental `L3+R3` debug-menu popups, or mismatched
     prompt-close labels (every `[Press B to Close]` must actually close on `B`).
  7. Cross-controller grip-angle mismatch (Quest/Index/Pico OpenXR `grip` vs `aim` + live tilt knob),
     decoupled-pitch gaze failing to highlight low/high world interactables, raw flat-screen
     smooth-turn stick leaking past VR Snap Turn in seated/interaction states, or **input/XInput
     masks swallowing an unowned native game button/trigger** (e.g., masking `LT` radio/dialogue
     under world-interact or distance guards — audit every mask against the native button table).
  8. Double-gamma on `*_TYPELESS` OpenXR swapchains (`dstRtv->GetDesc().Format`).
  9. Teleport `S_before \ S_after` trigger exit leaks & stale distant interactables.
  10. Steady-state per-frame RTV/SRV/object-scan churn causing VR reprojection judder.

## Crashes and soak

- **Soak before "ready".** A build isn't ready for a playtest until it has run several minutes of
  the heaviest gameplay it supports (combat with effects, crowds, fast traversal) over several
  fresh launches, with the crash count recorded. The five-minute first headset look comes earlier
  and doesn't wait for this ([playtest loop](../vr-feedback-loop/SKILL.md)). A few shots in a test
  room misses crashes that only come under load. Two to three fresh launches of five minutes each is
  a starting gate; a driver or development autopilot that plays the scene makes it cheap.
- **Count crashes per condition, alternating fresh launches.** Crashes are rare events: compare a
  suspect switch on and off over alternating fresh launches, and report launches, minutes and
  crashes per condition. A fix is proven when the on-condition's crash-free time would be very
  unlikely at the off-condition's rate, not when one run survives.
- **Keep a crash ledger.** Append every crash to a versioned table: signature (module and offset,
  or the engine's error ID), run, build, settings, what the game was doing. A signature seen three
  times gets its own trial count before any fix ships, and a fix that wasn't trialled stays an
  open issue.
- **One change per relaunch.** After a crash, write the signature and one hypothesis before
  launching again, and change one thing. Check hooked engine calls against every viewport and
  state they can meet (boot screens, menus) offline first: several guessed fixes in a few minutes
  of relaunches teach nothing.

## Read when you need it

| When | Read |
|---|---|
| Adding or changing an AA path, frame tracking, eye resources, visibility or supported hardware | [rendering-compatibility.md](references/rendering-compatibility.md): a required gate |
| Changing rendering costs, adding a broad workaround, entering a new scene type, preparing a release | [performance.md](references/performance.md): a required gate |
| Setting up captures; a check is UNSURE or INCONCLUSIVE; adding stronger stereo checks | [eye-images.md](references/eye-images.md) |
| Adding the second eye or a render hook; something breaks only in stereo; scale, overlays or held items look wrong | [stereo-faults.md](references/stereo-faults.md) |
| Flicker, or lights popping in the headset only | [eye-flicker.md](references/eye-flicker.md) |
| Building the launcher, unattended runs, driving menus, fake eyes | [launcher.md](references/launcher.md) |
| Scripting controls | [test-driver.md](references/test-driver.md) |
| Building the trace, or its session summary | [trace.md](references/trace.md) |
| Getting past the intro, or to a save deep in the game | [player-sim.md](references/player-sim.md) |

Record both gates' evidence and gaps in `STATUS.md`. A fast flat fallback passes neither.
