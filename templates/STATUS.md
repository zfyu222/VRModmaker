# Status — {{GAME_NAME}} (`{{GAME_SLUG}}`)

Updated: {{DATE}}

## Status board

- Stage: `PORT-00 / Research & Gameplay Analysis`
- Built and tested: none yet
- Built, pending headset check: none yet
- In progress: technical research (`RESEARCH.md`) & original gameplay analysis (`GAMEPLAY_ANALYSIS.md`)
- VR design review (`VR_DESIGN.md` SubAgent gate): `PENDING`
- Pre-QA implementation compliance & code quality review (`mod/` vs `VR_DESIGN.md` SubAgent gate): `PENDING`
- Blocked / waiting on human: none (default full-autonomous execution until final acceptance)
- Open bugs: 0 sev-1, 0 sev-2, 0 sev-3, 0 sev-4
- Next action: autonomously complete `RESEARCH.md` + `GAMEPLAY_ANALYSIS.md` -> `VR_DESIGN.md` (SubAgent reviewed) -> `CONTROLS.md` -> implementation -> pre-QA design-compliance & code quality review -> automated QA verification

## Current state

- Engine / Arch / API: `{{ENGINE}}` / `{{ARCH}}` / `{{GRAPHICS_API}}`
- Recommended route: `{{RECOMMENDED_ROUTE}}`
- Anti-cheat / DRM hint: `{{ANTICHEAT}}`
- Runtime target: OpenXR (default)
- Stereo strategy: TBD (prefer same-frame stereo where engine permits)
- Camera mode(s): TBD (see `CONTROLS.md`)
- Input mode(s): TBD (see `CONTROLS.md`)
- Comfort & anti-nausea gate: pending `CONTROLS.md` checklist
- Localization & bilingual VR UI gate (English + official Chinese / Chinese patch auto-adaptation): pending
- Game install lock owner: nobody

## Rendering compatibility

- Minimum capabilities: unknown
- Real-runtime graphics & gamma gate (`verify-graphics --strict-real-runtime` + `verify-gamma`): pending (`SINGLETHREADED=0`, `MultithreadProtected=1`, `adapterLuid` match, `srgb_blit_parity`, cached SRVs, concurrency probe, VR-vs-flat gamma parity)
- Locomotion, off-center turn & eye-height gate (`verify-controls --require-offcenter-turn`): pending (walk `dot >= 0.90` across `>=90°` turns, `|cam_y - orig_cam_y| <= 0.15 m`, startup-transient stability, off-center turn shift `<= 0.08 m`, menu button outcomes)
- Scene sweep, hand symmetry, 6-DOF decoupling & visual audit gate (`verify-scene-audit --require-visual-captures [--require-6dof-decoupling]`): pending (all collectible families static-batch/proxy audited, every trigger mechanism tested, teleport `S_before \ S_after` exit symmetry + cross-zone playthrough clean, floating UI `scrimDist > txtDist`, L/R hand parity + ergonomic `grip/pose` hand visuals, body-zone overlap priority, true 6-DOF weapon/aim decoupling when applicable, 5-category visual captures inspected)
- Combinations tested: none yet (mark each row `tested | experimental | untested | unsupported`)
- Unsupported settings & fallback: TBD

## Rendering workarounds

- None recorded yet. (Format: ID, commit, what is disabled/forced, fault fixed, A/B switch, scene cost, revisit trigger.)

## Feature-to-test coverage (100% live E2E gate)

Every implemented T1–T4 feature must map to a live automated verification pass (using env-gated GM/warp helpers for mid/late-game features when needed) before final human acceptance.

| Feature / Subsystem | Tier | Live E2E Scenario / GM Hook | Observed Outcome Verdict | Evidence Path |
| --- | --- | --- | --- | --- |

## Performance and release evidence

- Target budgets: TBD per representative gameplay scene
- Matched A/B runs: none yet
- Package audit (`release-audit`): not packaged
- GitHub release (`<english-name>-vrmod`, manual-gate only): `NOT STARTED` (waits for explicit human approval after headset acceptance)
- Social announcement (`release-promo`, optional manual-gate): `NOT STARTED`

## Waiting on the human

- [ ] Final end-to-end headset acceptance (after complete build passes `xr-sim`/`xr-tape`, `verify-stereo`, control checks, and soak): pending build completion
- [ ] Explicit human approval to publish to GitHub (`RELEASE_PERMISSION.md` = `APPROVED` → `vrmod.py release-publish`): pending acceptance & user confirmation (NEVER auto-run)

## Open issues

- None recorded yet.

## Crash ledger

| Date | Signature (module+offset / error) | Run | Build & settings | Activity | Issue |
| --- | --- | --- | --- | --- | --- |

## Log

### {{DATE}} — scaffold initialized

Initialized `games/{{GAME_SLUG}}` using `vrmod.py init`. Next: complete `vr-mod-research`.
