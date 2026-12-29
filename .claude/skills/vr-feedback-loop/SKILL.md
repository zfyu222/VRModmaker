---
name: vr-feedback-loop
description: Run text- and log-based VR playtest iterations without voice recording or UI. Use when collecting user feedback after a headset session, reproducing reported issues from logs or traces, logging bugs, applying the 3-attempt stall circuit breaker, or turning recurring fixes into shared guards.
---

# VR feedback loop (text / log / trace)

This workflow replaces voice-recorded playtesting with structured text notes, per-press control logs, and OpenXR/stereo traces. **Do not install or require microphone, audio, or Whisper tooling.**

1. The human plays with logging enabled and writes brief notes in `runs/PLAYTEST-<stage>.md` or `BUGS.md` (or replies in text).
2. For each reported issue, reproduce it without the human using the test driver, eye snapshots, `xr-sim`/`xr-tape`, or the saved trace (`vr-mod-test-harness`). If it cannot be reproduced, state what evidence or trace field is missing and ask the human.
3. Fix the root cause and prove the fix against the exact reproduction check (failed before, passes after).
4. Batch fixes before asking for the next headset session. Human headset time is reserved for feel, scale, comfort, and acceptance.

## Final end-to-end human acceptance (default autonomous mode)

In VRModmaker's default full-autonomous workflow, **do not interrupt execution mid-pipeline** for plan approval, gesture selection, or an early 5-minute headset check unless the user explicitly asks for staged gates.

Complete the full target scope (T1 camera/stereo -> T2 comfort/HUD/baseline controls -> T3+ tracked hands/interaction as hooks allow) and pass all automated headset-free checks first:
- OpenXR contract & wire checks (`vrmod.py run-xrsim --tape`, `vrmod.py verify-xr`)
- Real-runtime graphics, thread-safety & gamma parity checks (`vrmod.py verify-graphics --strict-real-runtime`, `vrmod.py verify-gamma`)
- Stereo image, freshness, upright, and flicker verdicts (`vrmod.py verify-stereo`)
- Locomotion vector, eye-height, and off-center turn-pivot checks (`vrmod.py verify-controls --require-offcenter-turn`)
- Full-scene asset/trigger sweep, dual-hand symmetry, body-zone overlap priority & 5-category visual capture audit (`vrmod.py verify-scene-audit --require-visual-captures`)
- Multi-launch soak stability with clean crash ledger

Only then hand over the complete build + a concise `runs/PLAYTEST-final.md` acceptance checklist covering:
- World scale, IPD, horizon level, and eye alignment
- Comfort & anti-nausea (snap/smooth turn, vignette, zero forced camera roll/takeovers)
- Controls, hand aiming, item pickup/interaction, and button fallbacks
- HUD/menu/cutscene readability and spatial audio

Record final acceptance in `STATUS.md` under `Waiting on the human` (`Final end-to-end headset acceptance: passed | failed | pending, date, findings`). If the user reports issues after acceptance, enter the reproduce-before-fix loop below.

### Pre-release PC gameplay recording launcher (handoff step — before release)

> **Lifecycle boundary:** Creating the Desktop recording launcher belongs **here (at the end of development / before human acceptance)**, NOT in `vr-mod-release` (which only consumes the recorded footage and deletes the launcher after publishing).

- Right before handing a finished, QA-verified build to the human for headset acceptance (while `RELEASE_PERMISSION.md` is still missing or `PENDING`), run:
  ```powershell
  .venv\Scripts\python.exe vrmod.py release-media <slug> --make-launcher
  ```
  This creates **`Desktop\Playtest_<slug>_VR_Record.bat`** (auto-inferring the game `.exe` from `TARGET_PROFILE.md`).
- Tell the human to **double-click `Playtest_<slug>_VR_Record.bat` on the Desktop** during pre-release playtesting: it launches the game (handling Steam relaunches), records clean 1080p 60fps `h264_nvenc` footage into `games/<slug>/release/raw_video/` (rolling latest 3 runs, cursor hidden), and stops & finalizes the MP4 automatically the moment the game exits — with **zero lingering background process**.
- Keep acceptance builds visually clean (debug overlays, FPS counters, and GM menus OFF) so the human's real acceptance playthrough doubles directly as release-grade footage for GitHub GIFs, highlight trailers, and YouTube — avoiding a redundant second playthrough at release time.
- Once the human approves and runs `vr-mod-release` (`release-publish`), the Desktop launcher is **automatically removed** (`--remove-launcher`), and even if invoked manually afterwards it skips recording (`[AUTO-OFF]`).

**Do NOT automatically start GitHub publishing after acceptance.** Once the human confirms the mod works cleanly in the headset, ask whether they want to proceed to the manual **Release (`vr-mod-release`)** step and wait for explicit instruction before touching `release-publish`.

## Structured text playtest script and control logging

Before each headset test, write a short checklist (under 15 items) in `runs/PLAYTEST-<stage>.md` with:
- Exact build/commit hash and launch command
- Numbered actions, expected result, and a blank `Actual:` line for text notes
- Comfort check line (nausea, eye strain, drift)

### Per-press controls recording (`controls.jsonl`)

Give local playtest builds an opt-in, per-session recorder capturing each action chain:
- Timestamp, active game context (`menu`, `on_foot`, `vehicle`, `cutscene`, etc.)
- Controller pose, button/axis inputs, arming state, ray hit
- What the mod sent to the game (native call, mouse, or virtual pad event)
- What the game actually accepted, read back from game state

Key rules:
- **Measure from intent to outcome.** Score error from where the player aimed/pressed to what the game actually executed, not between two internal mod values.
- **When scripts pass and the human still fails, record the human.** Enable `controls.jsonl` on the next text playtest rather than guessing with another synthetic script.
- **Count refused/no-op presses first.** Tally inputs that had no effect alongside refusal reasons before investigating subjective feel notes.
- **Archive logs before every new launch.** Copy logs, `controls.jsonl`, OpenXR traces, and snapshots into a timestamped folder under `runs/session-YYYYMMDD_HHMM/` when the game exits, and refuse to overwrite an unarchived human playtest session.

## Reproduce before fixing

Append each reported issue to `BUGS.md` with Severity `1..4`, Repro, Expected/Actual, Evidence paths, Hypothesis, Fix, and Verified status:
- **Sev 1**: crash, hard lock, or nausea-inducing (preempts current stage)
- **Sev 2**: core feature broken (reopens stage gate)
- **Sev 3**: wrong behavior with workaround
- **Sev 4**: polish or performance note

Rules:
- Label findings with evidence grades (`[STATIC]`, `[LIVE]`, `[HEADSET]`, `[INFERENCE]`). Never present a guess as proven.
- Never close a bug as "by design" from docs alone; verify from logs/trace which state the game was actually in.
- A repeat report that the trace cannot explain indicates a trace gap — add the missing field in the same pass.
- Give every fix not yet tested in-headset a concrete live check (what to do + which log line proves it).
- Never close a Sev-1/2 bug purely on your own authority; mark it fixed-pending-verification until a headset run confirms it.

## 3-Attempt stall circuit breaker

If **three distinct fix attempts or hypotheses fail** for the same bug or stage gate:
1. **Stop guessing.** Do not apply a fourth speculative patch.
2. Append a structured **Stall Report** to `DECISIONS.md`:
   - Problem and failing check / signature
   - Attempts 1–3: hypothesis, change made, exact evidence why it failed
   - Next fallback rung (different hook point, different stereo rung, or documented gap)
   - Specific data or action needed from the human to unblock
3. Autonomously switch to the next viable fallback rung (if one exists and preserves comfort/correctness) and log the transition in `DECISIONS.md`. Only pause and escalate to the human if all viable fallback rungs are exhausted or a hard external blocker (e.g. anti-cheat) prevents proceeding.

## Guards, not one-off fixes

When fixes accumulate one screen, menu, or cutscene at a time, pause and replace ad-hoc checks with one shared guard (verified by sweeping all known inputs against previous rules):

- **Unified screen-state classifier**: One module reads raw game state flags to classify `gameplay`, `menu`, `loading`, `cutscene`, or `photo_mode`. Log any unseen bitmask once without changing the current mode.
- **Headset always shows something**: Render stereo when active, fall back visibly to a flat panel during stalls (e.g. ~500 ms), never leave the user stuck on the runtime waiting screen.
- **Stereo-stack restart budget**: Provide a full reset path for the stereo pipeline after prolonged stalls (outside loading), capped (e.g. 3 restarts per 10 minutes) before standing down cleanly.
- **Unknown-state grace period**: Refuse briefly while state is unknown, then proceed with the safest default after a grace window (e.g. ~2 s) to prevent input/weapon deadlocks.
- **Rigid-matrix tolerance**: Accept harmless tiny uniform scale (e.g. 0.8–1.25 on orthogonal axes) by dividing it out, while still rejecting shear or mirrored transforms. Log counts per case.
- **Bounded per-level tables**: Evict stale, least-recently-seen entries when tables keyed by per-level objects approach capacity; never evict live objects.
- **Input reachability coverage**: Automated check presses every controller input per mode and asserts every required native game action is reachable (with explicit reasoned exclusions).

## Splitting work safely (Orchestrator + SubAgents)

Keep the main conversation small as the **Orchestrator & Final Gatekeeper**:
- **Main Orchestrator** owns `STATUS.md`, phase scheduling, the single game-install lock, and the final human acceptance handoff. It reads verdicts and short SubAgent reports rather than raw decompilations, images, or megabyte traces.
- **Stage- & issue-scoped SubAgents** keep design, engineering, and QA cleanly separated:
  - `RE & Tech Researcher` / `Gameplay Analyst` (discovery)
  - `VR Experience Designer` → independent `VR Experience Reviewer` (pure design & unbiased critique)
  - `VR Mod Engineer` (one per tier `T1`/`T2`/`T3+` or per bug in its own git worktree; owns compile→fix locally and returns commit + summary)
  - `VR QA & Verifier` (fresh throwaway context; runs `run-xrsim --tape`, `verify-xr`, `verify-stereo`, and soak checks so engineers never grade their own work; returns verdicts and evidence paths only)
- **One live game run at a time.** Never run two game instances or overwrite mod files while another SubAgent holds the install lock. Always remove temporary mod hooks after a test run, even on failure.
