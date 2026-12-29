# {{GAME_NAME}} VR Mod

**English** | [简体中文](README.zh-CN.md)

> **Unofficial Fan Mod** — This is a free, non-commercial, community-made VR modification and is not affiliated with or endorsed by the original developers or publisher of **{{GAME_NAME}}**. You must own a legitimate copy of the game to use this mod.
> Official Store Page: {{OFFICIAL_STORE_URL}}

---

## Project Overview

**{{GAME_NAME}} VR Mod** brings **{{GAME_NAME}}** into full 6DoF Virtual Reality on PCVR. Explore the world at true life-size scale with stereoscopic 3D vision, tracked motion-controller interactions, VR-adapted menus, and built-in comfort options.

## About {{GAME_NAME}}

{{GAME_INTRO_EN}}

## VR Showcase

<!-- Capture 3-5 clean in-VR screenshots showcasing VR hands, world interaction, VR menus/UI, and iconic scenes. Save them in docs/screenshots/ and update the filenames and captions below. -->

| VR View & World Scale | VR Hands & Interaction | VR Menu & UI |
| :---: | :---: | :---: |
| ![VR World View](docs/screenshots/01-vr-world.png) | ![VR Interaction](docs/screenshots/02-vr-interaction.png) | ![VR Menu](docs/screenshots/03-vr-menu.png) |
| *Full 6DoF stereoscopic view* | *Motion-controller interaction* | *VR-adapted interface* |

## VR Features

- **Full 6DoF Stereoscopic VR**: Look around naturally, lean in to inspect details, and experience the game world at true human scale.
- **Motion Controller Support**: Use your VR controllers for movement, turning, aiming/pointing, and interacting with objects and characters.
- **VR-Adapted Menus & UI**: Readable in-world or comfortably positioned menus and prompts designed for headsets.
- **Comfort & Accessibility Options**: Configurable snap turn or smooth turn, comfort vignette, seated/standing play support, and one-button view recentering.
- **Non-Destructive Install**: One-click installation and uninstallation that leaves your original game files and save games untouched.
- **Automatic Language Adaptation**: Works seamlessly with both the original English game and supported community localization patches, adapting VR menus and prompts automatically at launch.

<!-- Customize the list above with the specific VR features adapted for {{GAME_NAME}} (e.g., physical grabbing, diegetic inventory, weapon aiming, gesture shortcuts). Keep descriptions player-friendly — no technical internals or development history. -->

## Supported Platform & Game Version

| Item | Supported / Tested Value |
| --- | --- |
| **Platform** | {{GAME_PLATFORM}} |
| **Game Version / Build** | {{GAME_VERSION}} |
| **Mod Version** | v{{MOD_VERSION}} |
| **VR Runtime** | OpenXR (Virtual Desktop VDXR, SteamVR, Meta Quest Link, etc.) |

> **What happens if the game updates?**
> The installer and mod check the game version before running so an unsupported update will not corrupt your installation or saves. If the game updates, please check the [Releases](../../releases) page for a compatible mod update.

## Tested Hardware & Method

This mod has been developed and playtested on the following setup:

- **PC / GPU**: {{TESTED_GPU}}
- **VR Headset**: {{TESTED_HEADSET}}
- **Connection / Runtime**: {{TESTED_CONNECTION}}
- **Testing Method**: {{TESTED_METHOD_EN}}

Other OpenXR-compatible PCVR headsets (such as Valve Index, PICO, PSVR2 PC Adapter, or Meta Quest via Link / Steam Link) should also work, though button icons or performance may vary by setup.

## Installation & Uninstallation

### Quick Install (One-Click)

{{ZH_PATCH_NOTE_EN}}1. Download the latest **`{{REPO_NAME}}-v{{MOD_VERSION}}.zip`** from the [Releases](../../releases) page.
2. Extract the zip file to any convenient folder (for example, your Desktop or Downloads folder).
3. Double-click **`Install_VR_Mod.bat`**.
   - The script automatically detects your **{{GAME_NAME}}** folder (or asks you to drag-and-drop the folder if installed in a custom location).
   - It verifies your game version and installs the VR mod cleanly.
4. Put on your VR headset, connect to your PC (e.g., open Virtual Desktop / SteamVR / Link with OpenXR active), and launch **{{GAME_NAME}}** normally.

> **Windows SmartScreen / Antivirus Note**: Because this is an unsigned community mod, Windows Defender or SmartScreen may show a warning on first run. If you downloaded the release directly from this GitHub repository, click **More info → Run anyway** (or check the `.sha256` file on the Releases page).

### Quick Uninstall (One-Click)

1. Double-click **`Uninstall_VR_Mod.bat`** from the extracted mod folder.
2. The script removes only the VR mod files and verifies that your original flat-screen game is cleanly restored. Your save games are never deleted.

Bilingual offline install & usage manuals (`README.txt` and `使用说明.txt`) are also included inside the zip package.

## Quick Controls & Comfort Guide

| Action | Default Input |
| --- | --- |
| **Move** | Left Thumbstick |
| **Turn (Snap / Smooth)** | Right Thumbstick |
| **Interact / Select** | Right Trigger or Grip (see in-game guide) |
| **VR Menu / Pause** | Left Menu Button |
| **Recenter View** | Hold Left Stick Click / VR Menu → Recenter |

*(Adjust turning mode, comfort vignette, handedness, and seated/standing height anytime from the VR settings menu or configuration file.)*

## FAQ & Troubleshooting

- **Will this affect my save games?**
  No. The mod does not delete your saves, and uninstalling restores the original flat-screen game cleanly. Still, backing up saves before trying any mod is always good practice.
- **The game launches on my desktop monitor instead of in VR.**
  Make sure your headset is connected and your OpenXR runtime (Virtual Desktop VDXR, SteamVR, or Meta Quest Link) is active *before* launching the game.
- **My view height feels too tall or too short.**
  Use the **Recenter View** shortcut or toggle between Standing and Seated mode in the VR settings.
- **I found a problem or have a suggestion.**
  Please open an issue using our [Feedback Form](../../issues/new/choose) and mention your headset, GPU, and what happened.

## Credits, Documentation & License

- **License**: See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- **Design & Technical Notes**: Player-facing guides stay here; optional design or technical notes (if included) live separately under [`docs/`](docs/).
