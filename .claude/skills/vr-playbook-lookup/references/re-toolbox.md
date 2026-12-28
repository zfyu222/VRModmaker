# External RE Toolbox (`D:\StaticHanHua\Tools`)

VRModmaker reuses the pre-installed reverse-engineering tools configured in `tools.json` (overridable via gitignored `tools.local.json` or `VRMOD_RE_TOOLS_ROOT`) without duplicating binaries.

Run `.venv\Scripts\python.exe vrmod.py tools` to verify status, or `--check-rea` to run the full REA + Ghidra health check.

## Task-to-tool mapping for VR modding

| Target / task | Tool(s) | Typical VR modding use |
| --- | --- | --- |
| Native EXE/DLL, custom engines, Unity `GameAssembly.dll` (IL2CPP) | `rea` (`vrmod.py rea` / MCP `rea`), `ghidra-headless` | Search strings, trace xrefs, resolve containing procedure, decompile camera/projection/input functions, verify vtables and ABI |
| Unity Mono managed code (`Assembly-CSharp.dll`) | `dnspy` (`dnSpy.Console.exe`) | Decompile managed gameplay/camera/UI classes and locate Harmony hook targets |
| Unity assets & bundles | `assetripper`, `uabea` | Inspect prefabs, rigs, shaders, UI canvases, and scene hierarchies |
| Unity plugin loader & patching | `bepinex` (`0Harmony.dll`, `BepInEx.Core.dll`) | Reference loader/detour libraries for `unity-uuvr-hybrid` mods |
| Unreal Engine packages, meshes, skeletons, sockets | `umodel` (`umodel_64.exe`), `repak`, `unreal-assets` (`UnrealAssetProbe.exe`) | Extract weapon/hand bone hierarchies and socket names, unpack `.pak`, inspect `.uasset` JSON |
| Godot `.pck` archives & scripts | `gdre` (`gdre_tools.exe`) | Unpack `.pck` and recover GDScript/C# sources for camera/input analysis |
| Generic proprietary archives | `quickbms` | Inspect unknown archive containers |
| Native C/C++ API hooking | `minhook` (`native\MinHook`) | Reference x86/x64 trampoline hooking source for `vrframework` / custom mods |
| Patch generation & verification | `xdelta3`, `hdiffz`, `hpatchz` | Binary diffs and reversible patch tooling |

## REA + Ghidra workflow & Windows constraints

1. **Workspace MCP (`rea`)**: Configured in `.mcp.json` and `.codex/config.toml` with `REA_ANALYSIS_PROVIDER=ghidra` (Ghidra 12.1.4 + JDK 21 + Node 24).
   - For multi-step analysis on large binaries, prefer one MCP session:
     `open_binary` (`provider_id: "ghidra"`) -> `search_strings` -> `xrefs` -> `resolve_containing_procedure` -> `procedure_pseudo_code` -> `close_binary`.
2. **CLI (`vrmod.py rea`)**:
   ```powershell
   .venv\Scripts\python.exe vrmod.py rea doctor --provider ghidra --json
   .venv\Scripts\python.exe vrmod.py rea inspect "D:\real\game\Game.exe" --provider ghidra --json
   .venv\Scripts\python.exe vrmod.py rea search "D:\real\game\Game.exe" "Camera" --provider ghidra --json
   ```
3. **Windows NTFS path rule**: Windows REA Ghidra requires real local NTFS paths. It rejects UNC paths, symlinks, and NTFS junctions (e.g. linked `Game/` directories). `vrmod.py rea` guards against this automatically — copy only the needed EXE/DLL into `games/<slug>/runs/analysis/` with its SHA-256 recorded if the original install sits behind a link.
4. **Address discipline**: Record virtual address (VA), RVA, and raw file offset separately using PE section mapping; never conflate them.
5. **Read-only boundary**: Windows REA Ghidra is read-only static analysis (`[STATIC]`). Runtime verification (`[LIVE]`) requires a separate hook/trace/harness check, and visual acceptance (`[HEADSET]`) requires a headset look.
6. **Never commit outputs**: Keep decompiler exports, Ghidra projects, copied binaries, and analysis caches inside gitignored `runs/` or outside the repo.
