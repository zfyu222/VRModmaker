# Target Profile — {{GAME_NAME}}

Updated: {{DATE}}
Slug: `{{GAME_SLUG}}`

Tag every entry with `[SPEC]`, `[SOURCE]`, `[STATIC]`, `[LIVE]`, `[HEADSET]`, `[AUTHOR]`, `[INFERENCE]`, or `[UNKNOWN]`.

## Build & binary identity

- Game directory: `{{GAME_DIR}}`
- Target executable: `{{EXE_PATH}}`
- SHA-256: `{{EXE_SHA256}}` `[STATIC]`
- PE architecture: `{{ARCH}}` `[STATIC]`
- Engine: `{{ENGINE}}`
- Graphics API(s): `{{GRAPHICS_API}}`
- Anti-cheat / DRM hints: `{{ANTICHEAT}}`
- Recommended integration route: `{{RECOMMENDED_ROUTE}}`
- Official Chinese support: `[UNKNOWN]` (`yes` / `no — uses Chinese localization patch`)
- Compatible Chinese localization patch (if any): TBD (name, GitHub/download URL, patched EXE SHA-256 if modified; install order: **Chinese patch first → VR Mod second**)

## Automated static detection

{{DETECT_SECTION}}

## Verified runtime internals

Fill in only after confirming against the shipping binary or a live run.

- Process entry / loader path: `[UNKNOWN]`
- Frame boundary callback & thread: `[UNKNOWN]`
- Camera / view / projection ownership: `[UNKNOWN]`
- Culling frustum owner: `[UNKNOWN]`
- Secondary cameras (viewmodel, shadows, reflections, overlays): `[UNKNOWN]`
- Player movement / controller input path: `[UNKNOWN]`
- Skeleton / bone names (if applicable): `[UNKNOWN]`
- HUD / UI rendering system & prompt format: `[UNKNOWN]`
- Audio listener owner: `[UNKNOWN]`
- Save-game path (backup before testing): `[UNKNOWN]`

## Known obstacles

- None verified yet.
