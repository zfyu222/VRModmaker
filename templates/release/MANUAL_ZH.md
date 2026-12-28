# {{GAME_NAME}} VR Mod — 玩家使用说明书（简体中文）

> 如需英文说明书，请打开 **`MANUAL_EN.md`**。
> **非官方粉丝自制 Mod** — 免费、非商业，与游戏原开发商或发行商无关。
> 项目主页：{{GITHUB_REPO_URL}} | 游戏官方页面：{{OFFICIAL_STORE_URL}}

---

## 1. 项目简介

**{{GAME_NAME}} VR Mod** 将平面 PC 游戏 **{{GAME_NAME}}** 完整适配为 6DoF PCVR 体验，带来真实比例的立体沉浸感、体感手柄交互、专为头显优化的界面以及贴心的防晕眩设置。

## 2. 游戏介绍

{{GAME_INTRO_ZH}}

## 3. VR 适配性功能

- **完整 6DoF 立体视野**：自由转头与探身观察，感受真实比例的游戏世界。
- **VR 体感手柄支持**：使用左右手柄完成移动、转向与场景交互。
- **VR 化菜单与提示**：专为头显优化阅读距离与清晰度的界面。
- **防晕眩与舒适设置**：支持分段/平滑转向、晕动暗角、坐姿/站姿切换与一键重置视角。
- **安全无损安装**：自带一键安装与卸载脚本，不损坏原版文件与存档。
- **英文原版 / 汉化版自动适配**：同时兼容英文原版与汉化版游戏，运行时自动识别语言并适配 VR 菜单与提示文本。

## 4. 适配的游戏平台与版本号

- **游戏平台**：{{GAME_PLATFORM}}
- **适配游戏版本 / Build**：{{GAME_VERSION}}
- **当前 Mod 版本**：v{{MOD_VERSION}}
- **VR 运行时**：OpenXR（Virtual Desktop VDXR、SteamVR、Meta Quest Link 等）

## 5. 汉化补丁兼容与安装顺序

{{ZH_PATCH_SECTION_ZH}}

## 6. 测试设备与方法

- **电脑显卡**：{{TESTED_GPU}}
- **VR 头显**：{{TESTED_HEADSET}}
- **连接 / 串流方式**：{{TESTED_CONNECTION}}
- **测试方法**：{{TESTED_METHOD_ZH}}

## 7. 压缩包文件说明

- `Install_VR_Mod.bat` — 双击一键安装 VR Mod
- `Uninstall_VR_Mod.bat` — 双击一键卸载 VR Mod
- `MANUAL_ZH.md` — 本中文说明书
- `MANUAL_EN.md` — 英文说明书（English Manual）
- `LICENSE` 与 `THIRD_PARTY_NOTICES.txt` — 开源协议与第三方声明
- `payload/` 与 `scripts/` — Mod 本体与安装脚本（由一键脚本自动调用，无需手动复制）

## 8. 安装方法（一键安装）

> **安装顺序提醒**：如需配合汉化补丁游玩，**请务必先安装汉化补丁，再运行本 VR Mod 一键安装脚本**（VR Mod 叠加在汉化补丁之上，卸载 VR Mod 时也不会破坏已安装的汉化补丁）。

1. 先将整个压缩包**完整解压**到一个普通文件夹中（请勿直接在压缩软件预览窗口里双击脚本）。
2. 双击运行 **`Install_VR_Mod.bat`**。
3. 脚本会自动查找 **{{GAME_NAME}}** 的安装位置；如果安装在自定义路径，只需将游戏根目录文件夹拖入黑色窗口（或粘贴路径）后按回车即可。
4. 看到“安装完成 / Installation Complete”提示后即可关闭窗口。
5. 先连接好头显并开启串流/OpenXR 运行时（如 Virtual Desktop、SteamVR 或 Quest Link），再正常启动 **{{GAME_NAME}}** 即可进入 VR 模式。

*提示：如 Windows 弹出 SmartScreen 安全提示，点击“更多信息 → 仍要运行”即可。*

## 9. 卸载方法（一键卸载）

1. 双击运行 **`Uninstall_VR_Mod.bat`**。
2. 确认自动识别到的游戏目录（或输入您的自定义目录）。
3. 看到“卸载完成 / Uninstall Complete”提示即表示已恢复为纯净平面版游戏，您的游戏存档不会被删除。

## 10. 常用按键速查

| 功能 | 默认操作 |
| --- | --- |
| **移动** | 左手摇杆 |
| **转向（分段 / 平滑）** | 右手摇杆 |
| **交互 / 确认** | 右手扳机键或握持键 |
| **打开 VR 菜单 / 暂停** | 左手菜单键 |
| **重置视角 / 居中** | 长按左摇杆 / VR 菜单 → 重置视角 |

## 11. 常见问题排查

- **游戏只显示在电脑屏幕上，没有进入头显**：请确认在启动游戏前已经连好头显，并已开启 Virtual Desktop (VDXR) / SteamVR / Quest Link 等 OpenXR 运行时。
- **安装时提示游戏版本不匹配**：游戏可能发布了新版本更新，请前往 {{GITHUB_REPO_URL}}/releases 查看是否有适配新版本的 Mod 更新。
- **需要帮助或反馈问题**：请前往 {{GITHUB_REPO_URL}}/issues 提交反馈，并说明您的头显、显卡和遇到的问题现象。
