---
name: vr-game-design
description: Produce the original flat-game gameplay breakdown (GAMEPLAY_ANALYSIS.md), creatively design the pure VR experience blueprint (VR_DESIGN.md) without implementation compromises, benchmark exemplary VR games/mods, and run an independent SubAgent design review before technical mapping or coding.
---

# VR game design (pure experience blueprint + SubAgent review)

> **VRModmaker Autonomous Mode & SubAgent Isolation (Default):** Run this skill via three
> distinct fresh-context SubAgents coordinated by the main Orchestrator — (1) `Gameplay Analyst`
> for `GAMEPLAY_ANALYSIS.md`, (2) `VR Experience Designer` for `VR_DESIGN.md` (**context-isolated
> from raw RE dumps and hook difficulty** so implementation effort never compromises creativity),
> and (3) read-only `VR Experience Reviewer` for independent review. Execute Steps 1–4
> autonomously without pausing for human approval, and hand off to `VR Mod Engineer` for
> `CONTROLS.md` / `DECISIONS.md` only after `VR_DESIGN.md` reaches `APPROVED`.

## Step 1 — Original gameplay analysis (`GAMEPLAY_ANALYSIS.md`)

Walk through the flat-screen game **chronologically from Boot/Title → Prologue/Chapter 1 → Mid/Late Chapters → Climax/All Endings/Side Modes** (full playthrough traversal — not just a high-level summary), cross-checking against `RE & Tech Researcher`'s **asset/tool/interactable/widget name inventory** (names only, zero hook difficulty) plus walkthrough/observation data so no concrete object, console, or late-game sequence is skipped. Focus especially on **interactions and camera ownership**:

- **Chronological playthrough & camera-takeover ledger**: every chapter/beat's perspective(s),
  FOV shifts, head bob/shake, hit flinch, wake-ups, climbs, ladders, dialogues, close-up lock-ons,
  vehicles, death/ragdoll, and cutscenes.
- **Per-object interaction & UI inventory**: every concrete weapon, tool, pickup, consumable,
  door/lever/valve/terminal/minigame, vehicle, HUD/menu/sub-menu/popup/cursor, and exact input
  semantics (tap, hold, charge, chord, cursor/aiming).
- **Flat-to-VR friction list**: every flat-screen mechanic that causes nausea, eye strain,
  clumsiness, or immersion breaks if left unchanged.

## Step 2 — Full-read VR fundamentals, Tier-0 First Principles & `DESIGN-###` benchmark recall

> **Standing Rule — English-Only Knowledge Base & Lookup:** All framework knowledge-base files (`benchmarks/*.md`, `FIRST_PRINCIPLES.md`, skills, guides) and all `vrmod.py lookup` queries MUST be **pure English**. Always translate non-English gameplay concepts into English keywords/phrases before calling `vrmod.py lookup` (player-facing mod UI and release READMEs remain bilingual EN + ZH where applicable).

Before writing `VR_DESIGN.md`:

1. **Read `.agents/skills/vr-controls-design/` in full** (~59 KB across all 14 files — do NOT rely
   on fragment keyword lookup during design). Absorb all comfort, camera-takeover, archetype,
   handedness, body-zone, and interaction principles.
2. **ALWAYS read [benchmarks/FIRST_PRINCIPLES.md](benchmarks/FIRST_PRINCIPLES.md) (`FP-01`+, currently `FP-01`–`FP-10`, <8 KB) in full**
   for **every** game. This is an **open, bottom-up, evolvable** Tier-0 generative compass of
   independent perceptual/physical decision axes distilled from classic VR games/mods and headset
   evidence (plus `FP-08` novel-mechanic derivation & axis evolution). It ensures unprecedented
   mechanics lacking a prior `DESIGN-###` benchmark are derived cleanly from first principles rather
   than defaulting to lazy flat-screen ports.
3. **Mandatory `DESIGN-###` benchmark recall (on-demand Tier-1 library, English-only):**
   - Extract the game's core mechanic families from `GAMEPLAY_ANALYSIS.md` (e.g., locomotion,
     grappling/ziplines, weapons/scopes/archery/melee, cockpits/vehicles, tools/map/walkie-talkie,
     inventory/backpacks, puzzles, cutscenes, third-person/tabletop).
   - Consult [benchmarks/INDEX.md](benchmarks/INDEX.md) and run English-only programmatic recall
     for each mechanic family (read only the matched `DESIGN-###` card line ranges):
     ```powershell
     .venv\Scripts\python.exe vrmod.py lookup --design "<english-mechanic-query>"
     .venv\Scripts\python.exe vrmod.py lookup --principles
     ```
   - **Cite every matched `DESIGN-###` ID** in `VR_DESIGN.md` (or explicitly justify deliberate
     deviations when this game's identity calls for a different choice). Web-search additional
     precedents only if a genre/mechanic sits outside the library and `FP-08` needs extra context.

### Unified Knowledge Base Routing (6 English-Only Retrieval Entry Points)

| Entry Point | Corpus / Scope | When to Use |
| --- | --- | --- |
| `FIRST_PRINCIPLES.md` (`--principles`) + `--design "<q>"` | `.agents/skills/vr-game-design/benchmarks/` (`FP-01`–`FP-10` Tier-0 always-read + `DESIGN-001`–`DESIGN-025` Tier-1 English-only cards) | **Design phase (`vr-game-design`)** — always load `FP-01`–`FP-10`; recall `DESIGN-###` with English keywords per mechanic family |
| `--controls "<q>"` *(full read during design)* | `.agents/skills/vr-controls-design/` (~59 KB, 14 files) | **Read in full** during design; `--controls` for quick mid-coding/bug-fix recall |
| `--symptom "<q>"` | `vendor/vr-modding-playbook/docs/failure-atlas.md` (`FAIL-*`) & `symptom-index.md` | Stereo/render/camera bug differential diagnosis |
| `--pattern "<q>"` | `vendor/vr-modding-playbook/docs/pattern-catalog.md` (`CAM-*`, `STR-*`, etc.) | Proven technical implementation recipes |
| `--engine "<e>" --api "<a>"` | `vendor/vr-modding-playbook/tools/prior_art.py` | Engine/graphics-API prior art & route selection |
| `--guide "<q>"` | `vendor/vrframework/guides/` (~429 KB) | Custom-engine C++ hooking & adapter architecture |

## Step 3 — Lightweight dual-perspective brainstorm & pure VR blueprint (`VR_DESIGN.md`)

Before drafting `VR_DESIGN.md`, run **1 lightweight parallel brainstorm round** (2 short isolated
briefs, `<= 500` words each, zero RE/hook details) to prevent premature conservative convergence:
- **Perspective A (Radical Immersion & Physical Craft):** propose bold, tactile native-VR
  redesigns for the game's signature tools, objects, vehicles, puzzles, and diegetic UI.
- **Perspective B (Zero-Friction Comfort & UX):** cover the first 60 seconds, every menu/popup/
  terminal VR pointer, every forced camera takeover/cutscene, long-session ergonomics, and seated/
  one-handed accessibility.

The main `VR Experience Designer` synthesizes both briefs into `VR_DESIGN.md` with **strict design
purity** and tags every feature **`P0` (Must-Ship Signature VR Experience & Comfort Floor)** or
**`P1` (Bonus Depth)** so Gate #6 enforces 1-to-1 `P0` implementation compliance:

- **Zero technical implementation details**: no memory addresses, no hook names, no D3D/OpenXR API
  calls, no C++/C# class names, no "this looks hard to implement so let's skip it."
- **Ignore engineering effort during design**: design the highest-quality, most fun, most immersive
  VR version of this game imaginable, as if it were a flagship VR edition.
- **Be creative and VR-native**: actively design custom VR-only UI and spatial mechanics where they
  improve feel (e.g., bespoke weapon/tool wheels, diegetic wrist/chest displays, physical over-
  shoulder backpack or belt pouches, handheld 3D map/journal, spatial dialogue/inventory panels,
  custom VR aiming/inspection interactions).
- **Respect the game's identity & tempo**: added VR mechanics must elevate *this* game's core loop
  and pacing (e.g., high-speed arcade combat needs instant-access weapon wheels and optional quick
  reloads rather than slow tedious steps; stealth/survival shines with physical holsters and
  handheld tools).
- **Comfort & accessibility baked in**: every camera takeover has a clear VR solution, comfort-first
  defaults are specified, arm-fatigue risks are avoided, left-handed play is first-class, and every
  physical/gesture action has an ergonomic button fallback.
- **Default locomotion standard (HL2-style Hybrid: Smooth Walking + Jump-Only Teleport)**: for
  on-foot games, design normal traversal around smooth stick locomotion (head-relative default,
  controller-relative option) paired with **Jump-Only Teleport** (assisting/replacing jumps,
  crossing gaps, and reaching ledges/platforms, with crouch-aware clearance for low spaces/vents
  and edge safety where applicable). **Do NOT design a Full/Pure Teleport locomotion mode by
  default** — full/pure teleport-only traversal frequently causes trigger/clipping bugs and breaks
  flat-screen level/gameplay design; include it only when explicitly requested by the human owner
  for a game whose design permits it.
- **Three-State VR Camera & Comfort Law (Priority: Full 2D > 3D + Dynamic Vignette > Full 3D VR)**:
  - **State 1 (Full 3D VR, no forced vignette):** free head-look with no strong unanchored
    acceleration — including vehicles/platforms with a stable foreground visual reference (cockpit,
    dashboard, windshield/A-pillars, cabin, elevator cage, boat rail) at calm/moderate speed (do
    NOT force vignette; keep optional user override). Zero camera shake, headbob, or idle/seated sway.
  - **State 2 (3D VR + Dynamic Comfort Vignette):** free head-look during stick movement/sprint or
    unanchored/high-acceleration/rough passive traversal (grappling hooks, ziplines, jump pads,
    free-fall/drops, slides/dashes, open-air high-speed/rough vehicles). Keep horizon strictly level
    (zero Roll, forced pitch-to-anchor, shake, or FOV warp) with a smooth continuous vignette scaled
    by acceleration/angular velocity (live-adjustable and disableable). Grappling hooks/ziplines use
    6-DOF hand-aim + anchor highlight + haptic confirmation (plus button fallback; optional
    Blink-Grapple where design permits).
  - **State 3 (Full 2D Cinema plane):** world-locked stationary flat 2D screen ONLY when the game
    genuinely forces/locks head orientation and clean 3D decoupling (or stand-beside 3D view) is
    unavailable (cutscenes, locked-look climbs/mantles/finishers/falls, forced roll), with
    anti-flicker hysteresis ignoring brief jolts (`< 0.25 s`) & corner toasts and prompt release
    when player control returns.
- **Bilingual VR UI & localization readiness**: whenever the game supports Chinese (either official
  Chinese OR via a Chinese localization patch), design every mod-added VR text surface (VR menus,
  settings panels, floating tooltips, prompts, diegetic labels, subtitles) for **both English and
  Simplified Chinese**, automatically following the player's active game language with clean line
  wrapping, readable spacing, and zero missing-glyph boxes.
- **In-headset quick settings & 3D spatial-first UX (`P0`)**: include a compact **1-page bilingual
  in-headset quick settings panel** (live-writable height, turn, vignette, handedness, grip tilt,
  2D-cinema toggle, language — so players never take off the headset to edit INI files), prefer
  **true 3D world-space interaction/UI** (real 3D 6-DOF controllers/hands in menus, radial overlays
  AND empty-handed 3D gameplay when flat arms stay lowered; 3D rays & diegetic wrist-glance HUDs —
  never permanent black-bordered boxes or flat cinematic letterbox bars in 3D VR), pair native flat
  prompts with an unobtrusive **runtime companion VR prompt badge** (visible only when a native
  hint is active), and confirm hover/clicks with crisp visual highlight + a `15–25 ms` haptic tick.
- **Benchmark traceability & First-Principles derivation (`DESIGN-###` + `FP-01`–`FP-10`)**:
  cite every matched `DESIGN-###` card from Step 2 (or justify deliberate deviations), verify the
  entire blueprint against [benchmarks/FIRST_PRINCIPLES.md](benchmarks/FIRST_PRINCIPLES.md), and for
  every **novel/unprecedented mechanic** with no `DESIGN-###` precedent, apply **`FP-08`** to derive
  the VR mode across all active orthogonal decision axes (`FP-01`+) and document the derivation in
  `VR_DESIGN.md`.
- **Readable vision**: anyone reading `VR_DESIGN.md` should be able to vividly picture how the game
  looks, feels, and plays once inside the headset.

## Step 4 — Mandatory independent SubAgent design review

Before creating `CONTROLS.md` or writing any mod code, launch a **fresh-context SubAgent**
(role: `VR Experience Reviewer`, read-only) to critically audit `VR_DESIGN.md`.

Give the reviewer SubAgent:
1. Paths to `games/<slug>/GAMEPLAY_ANALYSIS.md`, `games/<slug>/VR_DESIGN.md`, `.agents/skills/vr-game-design/benchmarks/FIRST_PRINCIPLES.md`, `.agents/skills/vr-game-design/benchmarks/INDEX.md`, and `.agents/skills/vr-controls-design/`.
2. The exact review rubric below:
   - **Coverage against original gameplay**: Is every gameplay loop, context, camera takeover, UI screen, item/weapon type, and edge case from `GAMEPLAY_ANALYSIS.md` accounted for?
   - **Benchmark recall & First-Principles compliance (`DESIGN-###` & `FP-01`–`FP-10`)**: Were all relevant `DESIGN-###` benchmarks from `benchmarks/INDEX.md` / `vrmod.py lookup --design` actually consulted and cited (with clear rationale for any deviation)? For every **novel/unprecedented mechanic** lacking a precedent, did the Designer apply `FP-08` across all active axes (`FP-01`+) rather than falling back to a flat-screen port?
   - **VR-native ambition & creativity**: Did the author settle for lazy flat-screen ports anywhere a custom VR-native UI or spatial mechanic (like HL2VR weapon wheels, diegetic wrist displays, handheld maps, physical holsters/tools) would clearly make the experience far better?
   - **Comfort & anti-nausea rigor**: Does the design follow the **Three-State VR Camera & Comfort Law** (zero shake/sway + cockpit reference exemption in State 1; continuous acceleration/angular-velocity vignette + level horizon for unanchored/high-accel passive traversal like grappling/ziplines in State 2; world-locked 2D Cinema only on genuine forced head-lock with `< 0.25 s` anti-flicker hysteresis in State 3)? Any remaining forced roll, zero-depth HUD, eye strain, or "gorilla arm" fatigue traps? Are seated, standing, and left-handed players served?
   - **Gameplay tempo & ergonomics**: Do the proposed VR mechanics match the game's pacing and feel fun across hours of play, with clean button fallbacks?
   - **Pure-design discipline**: Did technical implementation excuses or low-level code details leak into `VR_DESIGN.md`?
3. Require the reviewer to return:
   - Verdict: `APPROVED` or `REVISE`
   - Concrete, numbered findings grouped by severity (`Must-Fix` / `Creative Upgrade` / `Minor`) with specific suggestions and VR game/mod references where helpful.

**Closing the review loop (autonomous, iterative `Designer <-> Reviewer`):**
- The `VR Experience Reviewer` is strictly **read-only** and **never edits `VR_DESIGN.md`**.
- The Orchestrator routes the reviewer's findings back to the **original `VR Experience Designer` SubAgent** (via `send_message`, preserving its design context).
- **Critical judgment, not blind compliance:** Reviewer comments are NOT automatically right. The Designer independently evaluates every finding and writes a point-by-point response in `## Design Review Record` at the bottom of `VR_DESIGN.md`:
  - **Accepted**: updates `VR_DESIGN.md` and explains what changed.
  - **Declined / Modified with rationale**: keeps or adapts its own design and gives a clear player-experience rationale for not adopting the reviewer's suggestion.
- After the Designer updates `VR_DESIGN.md` and records its responses, the Orchestrator sends it back to the **Reviewer** to re-review both the edits and the Designer's rebuttals (the Reviewer should objectively accept well-reasoned rebuttals rather than insisting dogmatically).
- Repeat the `Designer -> Reviewer -> Designer` loop until the Reviewer returns `APPROVED` (safety cap: max **3 rounds**; if a genuine design disagreement remains after Round 3, the Orchestrator records both positions in `DECISIONS.md` and makes the tie-breaking call).

## Step 5 — Handoff to technical mapping (`CONTROLS.md`)

Only **after** `VR_DESIGN.md` is `APPROVED`:
- Map each experience feature in `VR_DESIGN.md` against the confirmed hooks in `RESEARCH.md` inside
  `CONTROLS.md` (with completeness tiers `T1`–`T4`, bindings, live tunables, and `controls.jsonl`
  verification criteria).
- If a creative feature in `VR_DESIGN.md` cannot be built cleanly on the current hook set yet,
  **keep the ideal design intact in `VR_DESIGN.md`** and record the temporary engineering fallback
  or deferral explicitly in `DECISIONS.md` so nothing is silently forgotten.
- **Physical immersion must earn its cost (no invisible-prop miming):** Removing a flat game's quick
  1-click interaction in favor of physical VR handling (grabbing, eating, stowing) is only justified
  when the player genuinely lifts and sees the real 3D prop moving in their hand. If an engine's
  static batching or trigger-only object hierarchy prevents cleanly lifting a visible 3D mesh (and
  it cannot be cleanly unbatched/reconstructed), **do not ship empty-hand miming** — fall back
  honestly to crisp 1-click interaction for that item family and record the trade-off in `DECISIONS.md`.
