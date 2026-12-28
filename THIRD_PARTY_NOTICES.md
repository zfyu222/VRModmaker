# Third-Party Notices

This repository integrates and references the following open-source projects. Upstream repositories cloned into `vendor/` are gitignored and tracked at runtime via `vendor/MANIFEST.json` created by `scripts/setup_deps.ps1`.

| Project | Repository | License | Usage in VRModmaker |
| --- | --- | --- | --- |
| `vr-modding-with-agents` | https://github.com/Joe975/vr-modding-with-agents | MIT | Copied 5 non-voice skills (`vr-mod-research`, `vr-controls-design`, `vr-mod-test-harness`, `vr-mod-game-patches`, `vr-mod-release`) into `.agents/skills/` and `.claude/skills/`, plus `checklists/before-publishing.md`. `vr-playtest-loop` (voice/Whisper) is intentionally excluded. |
| `vr-modding-playbook` | https://github.com/phunkaeg/vr-modding-playbook | MIT (`tools/`, `tests/`, code samples) / CC BY 4.0 (`docs/`, root Markdown, `sources.yml`) | Cloned into `vendor/vr-modding-playbook/` as a lookup knowledge base (`failure-atlas.md`, `pattern-catalog.md`, `prior_art.py`) and compiled C++ reference math (`reference/`). |
| `xr-sim` | https://github.com/phunkaeg/xr-sim | MIT (bundled OpenXR/Vulkan headers retain Apache-2.0) | Cloned into `vendor/xr-sim/` and built locally (`x64`/`x86`) as a deterministic headset-free OpenXR runtime. |
| `xr-tape` | https://github.com/phunkaeg/xr-tape | MIT (bundled OpenXR headers retain Apache-2.0) | Cloned into `vendor/xr-tape/` and built locally (`x64`/`x86`) as an OpenXR API-layer recorder and wire-check suite. |
| `vrframework` | https://github.com/elliotttate/vrframework | MIT (derived from `praydog/REFramework`, MIT © praydog) | Cloned into `vendor/vrframework/` as an engine-agnostic C++ VR/modding core scaffold and porting guide (`IEngineAdapter`). |

When distributing any mod built using these references or tools, retain the applicable MIT / CC BY 4.0 / Apache-2.0 copyright notices and never redistribute proprietary game binaries, assets, decompiler outputs, or crash dumps.
