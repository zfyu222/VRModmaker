# {{GAME_NAME}} VR Mod — Player Manual (English)

> For the Chinese manual, please open **`MANUAL_ZH.md`**.
> **Unofficial Fan Mod** — Free, non-commercial, not affiliated with the original game developers or publisher.
> Project Page: {{GITHUB_REPO_URL}} | Official Game Page: {{OFFICIAL_STORE_URL}}

---

## 1. About This Mod

**{{GAME_NAME}} VR Mod** adapts **{{GAME_NAME}}** for full 6DoF PCVR play, bringing stereoscopic 3D immersion, motion-controller interaction, VR-adapted menus, and built-in comfort options.

## 2. About {{GAME_NAME}}

{{GAME_INTRO_EN}}

## 3. VR Features

- **Full 6DoF Stereoscopic VR**: Natural head tracking and true-to-life world scale.
- **Motion Controller Support**: Play with tracked left and right VR controllers.
- **VR-Adapted Menus & UI**: Comfortable, readable menus and prompts in VR.
- **Comfort Options**: Snap/smooth turning, vignette, seated/standing support, and quick recentering.
- **Clean Install & Uninstall**: One-click scripts that leave original game files and saves safe.
- **Automatic Language Adaptation**: Compatible with both the original English version and supported community localization patches (install any localization patch first, then install this VR Mod).

## 4. Supported Platform & Game Version

- **Platform**: {{GAME_PLATFORM}}
- **Tested Game Version / Build**: {{GAME_VERSION}}
- **Mod Version**: v{{MOD_VERSION}}
- **VR Runtime**: OpenXR (Virtual Desktop VDXR, SteamVR, Meta Quest Link, etc.)

## 5. Tested Hardware & Setup

- **GPU**: {{TESTED_GPU}}
- **Headset**: {{TESTED_HEADSET}}
- **Connection**: {{TESTED_CONNECTION}}
- **Testing Method**: {{TESTED_METHOD_EN}}

## 6. What's Inside This Package

- `Install_VR_Mod.bat` — Double-click for one-click installation
- `Uninstall_VR_Mod.bat` — Double-click for one-click uninstallation
- `MANUAL_EN.md` — This English manual
- `MANUAL_ZH.md` — Chinese manual (中文说明书)
- `LICENSE` & `THIRD_PARTY_NOTICES.txt` — Licensing and bundled open-source notices
- `payload/` & `scripts/` — Mod files and installer scripts (used automatically; no manual copying needed)

## 7. How to Install

1. Extract the entire zip archive to a folder (do not run scripts directly from inside the zip preview).
2. Double-click **`Install_VR_Mod.bat`**.
3. The installer automatically searches for **{{GAME_NAME}}**. If your game is in a custom folder, drag-and-drop the game folder into the window (or paste the path) and press Enter.
4. Wait for the `Installation Complete` message.
5. Start your VR headset connection (e.g., Virtual Desktop / SteamVR / Quest Link) and launch **{{GAME_NAME}}** normally.

*Note: If Windows SmartScreen warns about an unsigned script, click **More info → Run anyway**.*

## 8. How to Uninstall

1. Double-click **`Uninstall_VR_Mod.bat`**.
2. Confirm the detected game folder (or provide your custom folder).
3. Wait for `Uninstall Complete`. Only VR mod files are removed; your original game files and saves remain intact.

## 9. Quick Controls

| Action | Default Input |
| --- | --- |
| **Move** | Left Thumbstick |
| **Turn (Snap / Smooth)** | Right Thumbstick |
| **Interact / Select** | Right Trigger or Grip |
| **VR Menu / Pause** | Left Menu Button |
| **Recenter View** | Hold Left Stick Click / VR Menu → Recenter |

## 10. Troubleshooting

- **Game opens in flat-screen mode**: Connect your headset and activate your OpenXR runtime before starting the game.
- **Version mismatch message during install**: Your game may have received an update. Check {{GITHUB_REPO_URL}}/releases for an updated mod release.
- **Need help?**: Report an issue at {{GITHUB_REPO_URL}}/issues and include your headset, GPU, and a short description of what happened.
