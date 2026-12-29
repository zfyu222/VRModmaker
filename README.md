# VRModmaker

面向**任意平面 PC 游戏**的 AI VR 化 Mod **纯命令行工作流**（**无 UI、无语音反馈**）。

它融合了：
- **Agent 执行闭环与双目自动化验收**（来自 `Joe975/vr-modding-with-agents`，已彻底移除语音/Whisper 依赖）
- **跨引擎 VR 逆向知识库、C++ 数学参考库与无头显 OpenXR 运行时/校验层**（来自 `phunkaeg/vr-modding-playbook`、`xr-sim`、`xr-tape`）
- **引擎无关 C++ VR 注入脚手架**（来自 `elliotttate/vrframework`）
- **精简状态看板、3 次失败熔断、文本/日志反馈循环与统一证据分级**

## 目录结构

```text
VRModmaker/
├── AGENTS.md / CLAUDE.md       # AI Agent 入口指令与标准流水线
├── vrmod.py                    # 纯 CLI 编排器（Python 标准库）
├── vrmod_lib/                  # 检测、脚手架、Playbook 检索、RE 工具箱、校验、GitHub 发布与社区宣发模块
├── tools.json                  # 外部逆向工具箱索引（复用 D:\StaticHanHua\Tools，不复制大文件）
├── publish.example.json        # Reddit / Discord 宣发频道配置模板（复制为 gitignored 的 publish.local.json）
├── .mcp.json / .codex/config.toml # 工作区 REA + Ghidra MCP 配置
├── .agents/skills/             # 8 个模块化 Skill（含 vr-game-design，同步镜像至 .claude/skills/）
├── .claude/skills/             # Claude Code 镜像 Skill 目录
├── templates/                  # 新游戏初始化模板（10 份活文档）及 release/ 发布包与双语说明模板
├── checklists/                 # 发布前合规检查清单
├── scripts/
│   ├── setup_deps.ps1          # 拉取 vendor/ 上游仓库并同步非语音 MIT Skill
│   ├── sync_skills.ps1         # 镜像 .agents/skills -> .claude/skills
│   └── build_native.ps1        # 使用 NMake 编译 xr-sim / xr-tape (x64+x86) 与数学单测
├── tests/test_workflow.py      # 端到端自动化验证测试
├── vendor/                     # (gitignored) 上游仓库与 MANIFEST.json
└── games/<slug>/               # (按需创建) 单个游戏的 Mod 工作区（mod/、runs/、活文档）
```

## 快速上手

### 1. 环境自检

```powershell
.venv\Scripts\python.exe vrmod.py doctor
```

如需重新拉取/更新上游依赖或重新编译原生 OpenXR 测试工具：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup_deps.ps1
powershell -ExecutionPolicy Bypass -File scripts/build_native.ps1 -Arch all
```

### 2. 探测游戏并初始化工作区

```powershell
# 静态识别 PE 架构、SHA-256、引擎、图形 API、反作弊提示及推荐路线
.venv\Scripts\python.exe vrmod.py detect "D:\Games\SomeGame"

# 创建 games/some-game/（含 10 份活文档、mod/、runs/）
.venv\Scripts\python.exe vrmod.py init some-game --name "Some Game" --game-dir "D:\Games\SomeGame"

# 查看所有游戏工作区状态
.venv\Scripts\python.exe vrmod.py status
```

### 3. 在 AI Coding Agent 中全自动启动

进入 `games/<slug>/`（或根目录），告诉 Codex / Claude Code：

> 读取 `AGENTS.md`，为 `games/<slug>` 全自动执行完整 VR Mod 开发流程（技术调研 + 原始玩法拆解 `GAMEPLAY_ANALYSIS.md` → 不考虑实现成本的纯 VR 体验创意设计 `VR_DESIGN.md` + 独立 SubAgent 评审 → `CONTROLS.md` 技术映射 → 分层实现 → **测试前独立只读设计对照与代码质量审查（缺漏/假实现直接打回继续开发）** → 无头显 OpenXR 与双目自动化验收），全部通过后输出 `VR_DESIGN.md` 与最终验收清单供我统一实机验收。

默认采用**全自动端到端（至最终实机验收）+ 人工确认后手动发布 + 主对话编排 / SubAgent 分工模式**：
- **主对话（Orchestrator）** 保持轻上下文，只管推进阶段、管理游戏目录锁、跟踪 `STATUS.md` 和最终向你交付验收；
- **7 类自动执行 SubAgent + 1 类人工触发发布 SubAgent**：`RE & Tech Researcher`（技术逆向）与 `Gameplay Analyst`（原玩法拆解，可并行）→ 上下文隔离的 `VR Experience Designer`（不看底层逆向细节，专注创意与体验，参考《半条命2 VR》《Alyx》《NomaiVR》《Skyrim VR》等设计 VR 专属 UI/机制）→ 独立只读 `VR Experience Reviewer` 循环评审把关（原设计者自主判断采纳或反驳）→ 按里程碑（`T1`/`T2`/`T3+`）分工的 `VR Mod Engineer` 落地实现 → **独立只读 `VR Implementation & Design-Compliance Reviewer`（测试前硬门禁：直接审查 `mod/` 源码是否真正兑现 `VR_DESIGN.md`/`CONTROLS.md` 全部核心设计，严禁右摇杆假瞄准/写死占位 HUD/无依据悄悄降级，同时审查代码与 Hook 质量；未通过则直接打回 Engineer 继续开发直至 `APPROVED`）** → 独立 `VR QA & Verifier` 无头显验真（仅在实现审查 `APPROVED` 后启动，强制**全功能 100% 实机覆盖**与 **6-DOF 脱头手瞄校验**，中后期玩法允许并鼓励编写受环境变量门控的 GM/瞬移测试辅助快速遍历，正常游玩完全静默）→ **人工确认无问题后才触发的 `VR Release Manager`**（绝不自动发布）。
- 技术取舍和降级只在后续 `CONTROLS.md`/`DECISIONS.md` 中显式记录，人类仅在最终构建完成并通过全部自动化校验后统一实机验收；**最终确认无问题后，再由你明确指令执行 GitHub 发布步骤**。

### 4. 外部逆向工具箱（复用 `D:\StaticHanHua\Tools`）与知识库检索

```powershell
# 查看 15 个已接入逆向工具状态并检测 REA + Ghidra
.venv\Scripts\python.exe vrmod.py tools --check-rea

# 通过带 NTFS 路径守卫的 CLI 调用 REA + Ghidra（拒绝 UNC/软链接/junction）
.venv\Scripts\python.exe vrmod.py rea inspect "D:\real\game\Game.exe" --provider ghidra --json

# 大体量技术文档按需检索（Playbook ~2.7MB / vrframework 指南 ~429KB，避免通读）
.venv\Scripts\python.exe vrmod.py lookup --symptom "canted"
.venv\Scripts\python.exe vrmod.py lookup --pattern "CAM-001"
.venv\Scripts\python.exe vrmod.py lookup --engine unreal --api d3d11
.venv\Scripts\python.exe vrmod.py lookup --guide "stereo"

# 交互与防晕设计阶段请直接整篇通读 .agents/skills/vr-controls-design/（仅 ~59KB）；
# 以下 --controls 仅用于编码/修 Bug 时的快速回查：
.venv\Scripts\python.exe vrmod.py lookup --controls "takeover"
```

如需在其他机器覆盖外部工具根目录，可设置环境变量 `VRMOD_RE_TOOLS_ROOT` 或创建 gitignored 的 `tools.local.json`。

### 5. 无头显自动化验证（OpenXR + 双目图像）

```powershell
# 在 xr-sim 虚拟运行时 + xr-tape 协议记录层下运行并自动校验（不改系统注册表）
.venv\Scripts\python.exe vrmod.py run-xrsim --exe C:\path\to\app.exe --tape --out games\<slug>\runs\xr-check

# 单独校验已有 xr-tape 追踪文件
.venv\Scripts\python.exe vrmod.py verify-xr games\<slug>\runs\xr-check\xrtape\<trace>.ndjson --expect-runtime xr-sim

# 真机图形、线程安全与 sRGB 契约校验（拦截 SINGLETHREADED 崩溃、缺少多线程锁、LUID 不匹配、TYPELESS 双重 Gamma）
.venv\Scripts\python.exe vrmod.py verify-graphics games\<slug>\runs\xr-check\snapshots\xr_bridge.log --require-api d3d11 --strict-real-runtime

# VR 眼图与平屏参考帧伽马/暗部亮度一致性校验（自动拦截双重 Gamma 洗白/暗部条纹与黑电平压死）
.venv\Scripts\python.exe vrmod.py verify-gamma games\<slug>\runs\xr-check\snapshots\vr_left.png games\<slug>\runs\xr-check\snapshots\flat_ref.png

# 多朝向行走向量、站立眼高基线与非原点转身零位移校验（拦截方向偏 90°、身高飘高、转身画圆弧）
.venv\Scripts\python.exe vrmod.py verify-controls games\<slug>\runs\xr-check\snapshots\controls.jsonl --require-offcenter-turn

# 全场景资产/触发器巡检、左右手对称、身体热区优先级、真 6-DOF 武器解耦与 5 类强制视觉截图门禁
.venv\Scripts\python.exe vrmod.py verify-scene-audit games\<slug>\runs\xr-check\snapshots\scene_audit.json --e2e games\<slug>\runs\xr-check\snapshots\e2e_results.json --require-visual-captures --require-6dof-decoupling

# 双目画面/刷新/翻转/闪烁/性能 A/B 判定（仅输出简短 VERDICT）
.venv\Scripts\python.exe vrmod.py verify-stereo frame_check left.png right.png --reject waiting.png --ref golden_left.png
.venv\Scripts\python.exe vrmod.py verify-stereo eye_freshness --hold h1.png h2.png --move m1.png m2.png
.venv\Scripts\python.exe vrmod.py verify-stereo upright_check mirror.png left.png --half left
```

### 6. 发布到 GitHub（人工确认门禁，不自动执行）

> **注意**：发布步骤**绝不会**在自动化流程末尾自动运行，必须等你实机验收确认没有任何问题并明确指令发布后才执行。

- **GitHub 仓库统一命名**：`<游戏英文名>-vrmod`（小写短横线，如 `off-peak-vrmod`）。
- **面向普通玩家的双语 README**：默认英文 `README.md`（顶部链接至中文 `README.zh-CN.md`，双向互链），包含项目简介、游戏介绍、VR 实机功能截图（`docs/screenshots/`）、VR 适配性功能、适配的游戏平台与版本号、测试设备与方法（默认 `NVIDIA GeForce RTX 5080 + Meta Quest 3 + Virtual Desktop`）以及安装卸载方法；**不写底层技术细节与开发修 Bug 过程**（技术与设计细节另放其他文档）。
- **玩家压缩包（`<游戏英文名>-vrmod-v<版本号>.zip` + `.sha256`）**：内置双击一键安装脚本（`Install_VR_Mod.bat`）、双击一键卸载脚本（`Uninstall_VR_Mod.bat`）以及中英文双语离线使用说明（`README.txt` / `使用说明.txt`）。

- **双语（英文 + 简体中文）与汉化补丁兼容规范（开发与发布通用）**：
  - 无论游戏是**自带官方中文**还是通过**汉化补丁**支持中文，VR Mod 内所有新增文字（VR 菜单、设置项、按键提示、浮空引导、随身 HUD 标签等）都必须同时支持**英文 + 简体中文**（含可靠的中文字体回退，杜绝方块字），并**在运行时自动识别玩家当前是英文版还是中文/汉化版**动态切换（同时保留 `language = auto | en | zh` 手动覆盖项）。
  - 对于依赖汉化补丁的游戏，依赖方向固定为 **VR Mod 叠加在汉化补丁之上（先安装汉化补丁，再安装 VR Mod）**；单一 VR Mod 必须同时兼容英文原版与汉化版。
  - 在中文说明（`README.zh-CN.md` / `使用说明.txt`）中需写明兼容的汉化补丁名称、安装顺序（先汉化后 VR Mod）与下载地址（通过 `--find-zh-patch` 优先检索作者自己的 GitHub 仓库匹配汉化补丁地址）。

```powershell
# 1. 生成发布暂存区（games/<slug>/release/，门禁默认 PENDING；--find-zh-patch 自动检索自己 GitHub 仓库中的汉化补丁）
.venv\Scripts\python.exe vrmod.py release-init <slug> --version 1.0.0 --owner <github-user> --platform "Steam (PC)" --game-version "<version>" --find-zh-patch

# 2. 放入 Mod 成品至 release/package/payload/，放入 VR 功能截图至 release/repo/docs/screenshots/，完善中英 README 与说明书

# 3. 执行发布前自动化合规与纯净度审计（校验命名、双语互链、无技术/开发黑话泄漏、截图存在、无本地路径/游戏数据泄漏）
.venv\Scripts\python.exe vrmod.py release-audit <slug>

# 4. 打包玩家压缩包及 SHA-256 校验文件（测试解压 -> 一键安装 -> 游玩 -> 一键卸载）
.venv\Scripts\python.exe vrmod.py release-pack <slug>

# 5. 仅在人类明确确认发布（将 RELEASE_PERMISSION.md 改为 APPROVED）后预览并发布至 GitHub
.venv\Scripts\python.exe vrmod.py release-publish <slug> --confirm-human-approved --dry-run
.venv\Scripts\python.exe vrmod.py release-publish <slug> --confirm-human-approved

# 6. （可选，同样受人工门禁控制）生成并发送 Reddit / Discord / Flat2VR / Steam 指南 / B 站宣发文案
#    密钥请通过环境变量 VRMOD_REDDIT_* / VRMOD_DISCORD_WEBHOOK_URL 提供（频道可复制 publish.example.json -> publish.local.json）
.venv\Scripts\python.exe vrmod.py release-promo --check-config
.venv\Scripts\python.exe vrmod.py release-promo <slug>
.venv\Scripts\python.exe vrmod.py release-promo <slug> --post-all --confirm-human-approved --dry-run
.venv\Scripts\python.exe vrmod.py release-promo <slug> --post-all --confirm-human-approved
```

### 7. 运行工作流自检

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe vendor/xr-tape/tools/xrtape_selftest.py
```

## 开源归属

详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
