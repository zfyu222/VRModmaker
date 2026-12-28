[CmdletBinding()]
param(
    [switch]$Update
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$vendorDir = Join-Path $repoRoot 'vendor'
$skillsDst = Join-Path $repoRoot '.agents\skills'
$checklistsDst = Join-Path $repoRoot 'checklists'
$utf8NoBom = [Text.UTF8Encoding]::new($false)

New-Item -ItemType Directory -Force -Path $vendorDir | Out-Null
New-Item -ItemType Directory -Force -Path $skillsDst | Out-Null
New-Item -ItemType Directory -Force -Path $checklistsDst | Out-Null

$repos = @(
    [ordered]@{
        Name    = 'vr-modding-playbook'
        Url     = 'https://github.com/phunkaeg/vr-modding-playbook.git'
        License = 'MIT (code) / CC BY 4.0 (docs)'
    },
    [ordered]@{
        Name    = 'xr-sim'
        Url     = 'https://github.com/phunkaeg/xr-sim.git'
        License = 'MIT (bundled OpenXR/Vulkan headers: Apache-2.0)'
    },
    [ordered]@{
        Name    = 'xr-tape'
        Url     = 'https://github.com/phunkaeg/xr-tape.git'
        License = 'MIT (bundled OpenXR headers: Apache-2.0)'
    },
    [ordered]@{
        Name    = 'vrframework'
        Url     = 'https://github.com/elliotttate/vrframework.git'
        License = 'MIT (derived from praydog/REFramework)'
    },
    [ordered]@{
        Name    = 'vr-modding-with-agents'
        Url     = 'https://github.com/Joe975/vr-modding-with-agents.git'
        License = 'MIT'
    }
)

$manifestRepos = [ordered]@{}

foreach ($repo in $repos) {
    $dst = Join-Path $vendorDir $repo.Name
    if (Test-Path -LiteralPath (Join-Path $dst '.git')) {
        if ($Update) {
            Write-Host "Updating $($repo.Name)..."
            & git -C $dst pull --ff-only
            if ($LASTEXITCODE -ne 0) {
                throw "git pull failed for $($repo.Name)"
            }
        } else {
            Write-Host "Using existing $($repo.Name) (pass -Update to pull)."
        }
    } else {
        if (Test-Path -LiteralPath $dst) {
            Remove-Item -LiteralPath $dst -Recurse -Force
        }
        Write-Host "Cloning $($repo.Name)..."
        & git clone --depth 1 $repo.Url $dst
        if ($LASTEXITCODE -ne 0) {
            throw "git clone failed for $($repo.Name)"
        }
    }

    $commit = (& git -C $dst rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $commit) {
        throw "Could not read HEAD commit for $($repo.Name)"
    }
    $shortCommit = (& git -C $dst rev-parse --short HEAD).Trim()
    $manifestRepos[$repo.Name] = [ordered]@{
        url          = $repo.Url
        commit       = $commit
        short_commit = $shortCommit
        license      = $repo.License
    }
}

$manifest = [ordered]@{
    generated_utc = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
    repos         = $manifestRepos
}
$manifestPath = Join-Path $vendorDir 'MANIFEST.json'
$manifestJson = $manifest | ConvertTo-Json -Depth 5
[IO.File]::WriteAllText($manifestPath, $manifestJson, $utf8NoBom)

# Copy MIT skills from vr-modding-with-agents, explicitly skipping vr-playtest-loop (no voice/Whisper).
$joeRoot = Join-Path $vendorDir 'vr-modding-with-agents'
$selectedSkills = @(
    'vr-mod-research',
    'vr-controls-design',
    'vr-mod-test-harness',
    'vr-mod-game-patches',
    'vr-mod-release'
)

foreach ($skill in $selectedSkills) {
    $src = Join-Path $joeRoot "skills\$skill"
    $dst = Join-Path $skillsDst $skill
    if (-not (Test-Path -LiteralPath $src -PathType Container)) {
        throw "Expected skill directory missing: $src"
    }
    if (Test-Path -LiteralPath $dst) {
        Remove-Item -LiteralPath $dst -Recurse -Force
    }
    Copy-Item -LiteralPath $src -Destination $dst -Recurse -Force

    # Rewrite links referencing vr-playtest-loop to vr-feedback-loop (BOM-free UTF-8).
    $mdFiles = Get-ChildItem -LiteralPath $dst -Recurse -File -Filter '*.md'
    foreach ($file in $mdFiles) {
        $text = [IO.File]::ReadAllText($file.FullName, $utf8NoBom)
        $updated = $text -replace '\.\./vr-playtest-loop/SKILL\.md(?:#[A-Za-z0-9_-]+)?', '../vr-feedback-loop/SKILL.md'
        if ($updated -ne $text) {
            [IO.File]::WriteAllText($file.FullName, $updated, $utf8NoBom)
        }
    }
}

# Re-apply VRModmaker autonomous-mode override headers to upstream research/controls skills.
$researchSkill = Join-Path $skillsDst 'vr-mod-research\SKILL.md'
if (Test-Path -LiteralPath $researchSkill -PathType Leaf) {
    $rt = [IO.File]::ReadAllText($researchSkill, $utf8NoBom)
    if ($rt -notmatch 'VRModmaker Autonomous Mode') {
        $override = "# VR mod research`r`n`r`n> **VRModmaker Autonomous Mode (Default):** Complete ``RESEARCH.md`` before writing mod code, then`r`n> autonomously choose the strongest evidence-backed route (OpenXR default, best supported stereo`r`n> rung, existing framework if viable), log the decision in ``DECISIONS.md``, and proceed directly to`r`n> ``CONTROLS.md`` and implementation without waiting for human sign-off. Pause only on hard blockers`r`n> (e.g., anti-cheat/DRM prohibition or missing target files)."
        $rt = [regex]::new([regex]::Escape('# VR mod research')).Replace($rt, $override, 1)
    }
    if ($rt -notmatch 'D3D11 single-threaded device trap') {
        $d3dNote = "- Graphics API (D3D11, D3D12, Vulkan): decides the swapchain and texture-sharing code.`r`n  - **D3D11 single-threaded device trap (critical for Unity 5.x & older DX11 engines):** Check ``ID3D11Device::GetCreationFlags()`` during the earliest native probe. If ``D3D11_CREATE_DEVICE_SINGLETHREADED`` is set, isolate the engine device on its render thread and create a dedicated multithreaded ``xrDevice`` (``SINGLETHREADED=0``, ``ID3D10Multithread::SetMultithreadProtected(TRUE)``) on the same ``IDXGIAdapter`` bridged via ``IDXGIKeyedMutex`` shared textures, with cached per-eye SRVs."
        $rt = [regex]::new([regex]::Escape('- Graphics API (D3D11, D3D12, Vulkan): decides the swapchain and texture-sharing code.')).Replace($rt, $d3dNote, 1)
    }
    if ($rt -notmatch 'Camera\.main.*original eye-height trap') {
        $camNote = "- Patches inside the render pipeline can damage the picture for every camera; check the flat view`r`n  after adding one ([stereo faults](../vr-mod-test-harness/references/stereo-faults.md#stereo-side-effects)).`r`n- **Unity ``Camera.main`` & original eye-height trap:** When disabling ``mainCam.enabled = false`` for manual same-frame ``Camera.Render()``, Unity returns ``null`` from ``Camera.main``. Cache the live active VR ``Camera`` reference across all gameplay/UI code, and record original ``Main Camera.transform.localPosition.y`` before overriding transforms so standing VR eye height matches the original flat game."
        $rt = [regex]::new([regex]::Escape("- Patches inside the render pipeline can damage the picture for every camera; check the flat view`r`n  after adding one ([stereo faults](../vr-mod-test-harness/references/stereo-faults.md#stereo-side-effects)).")).Replace($rt, $camNote, 1)
    }
    [IO.File]::WriteAllText($researchSkill, $rt, $utf8NoBom)
}
$controlsSkill = Join-Path $skillsDst 'vr-controls-design\SKILL.md'
if (Test-Path -LiteralPath $controlsSkill -PathType Leaf) {
    $ct = [IO.File]::ReadAllText($controlsSkill, $utf8NoBom)
    if ($ct -notmatch 'VRModmaker Autonomous Mode') {
        $override = "# VR controls design`r`n`r`n> **VRModmaker Autonomous Mode (Default):** Do **not** pause to ask the human to pick gestures or`r`n> approve ``CONTROLS.md`` before building. Read this entire skill folder (``~59 KB``), autonomously`r`n> design the best genre-fit VR controls and anti-nausea defaults in ``CONTROLS.md``, keep every`r`n> threshold and gesture live-configurable with a button fallback, log major choices in`r`n> ``DECISIONS.md``, and proceed directly to implementation. The human reviews and tunes everything at`r`n> final end-to-end acceptance."
        $ct = [regex]::new([regex]::Escape('# VR controls design')).Replace($ct, $override, 1)
        [IO.File]::WriteAllText($controlsSkill, $ct, $utf8NoBom)
    }
}
$harnessSkill = Join-Path $skillsDst 'vr-mod-test-harness\SKILL.md'
if (Test-Path -LiteralPath $harnessSkill -PathType Leaf) {
    $ht = [IO.File]::ReadAllText($harnessSkill, $utf8NoBom)
    if ($ht -notmatch 'Real-runtime graphics & thread-safety gate') {
        $gfxBlock = "## Real-runtime graphics & thread-safety gate (D3D11 / OpenXR)`r`n`r`n- Run ``vrmod.py verify-graphics <xr_bridge.log> --require-api d3d11`` and require ``VERDICT PASS`` (verifies OpenXR-bound device has ``SINGLETHREADED=0``, ``ID3D10Multithread``/``ID3D11Multithread`` enabled, ``adapterLuid`` match, clean ``SharedEyeBridge`` / ``IDXGIKeyedMutex``, zero ``D3D11 ERROR``/``CORRUPTION``, and clean swapchain RTVs).`r`n- Never pass a ``D3D11_CREATE_DEVICE_SINGLETHREADED`` game device to ``xrCreateSession``; isolate it and use a dedicated multithreaded ``xrDevice`` + ``IDXGIKeyedMutex`` shared textures with cached per-eye SRVs.`r`n- Support env-gated ``<MOD>_D3D11_DEBUG=1`` (D3D11 Debug Layer) and ``<MOD>_XR_CONCURRENCY_PROBE=1`` (background concurrency probe under ``xr-sim``), plus a realistic high-res (e.g. ``3072x3264``) / 32-bit VAS headroom check before headset handoff.`r`n`r`n## Full feature coverage & env-gated GM test hooks"
        $ht = [regex]::new([regex]::Escape('## Full feature coverage & env-gated GM test hooks')).Replace($ht, $gfxBlock, 1)
    }
    if ($ht -notmatch 'Full feature coverage & env-gated GM test hooks') {
        $gmBlock = "## Real-runtime graphics & thread-safety gate (D3D11 / OpenXR)`r`n`r`n- Run ``vrmod.py verify-graphics <xr_bridge.log> --require-api d3d11`` and require ``VERDICT PASS`` (verifies OpenXR-bound device has ``SINGLETHREADED=0``, ``ID3D10Multithread``/``ID3D11Multithread`` enabled, ``adapterLuid`` match, clean ``SharedEyeBridge`` / ``IDXGIKeyedMutex``, zero ``D3D11 ERROR``/``CORRUPTION``, and clean swapchain RTVs).`r`n- Never pass a ``D3D11_CREATE_DEVICE_SINGLETHREADED`` game device to ``xrCreateSession``; isolate it and use a dedicated multithreaded ``xrDevice`` + ``IDXGIKeyedMutex`` shared textures with cached per-eye SRVs.`r`n- Support env-gated ``<MOD>_D3D11_DEBUG=1`` (D3D11 Debug Layer) and ``<MOD>_XR_CONCURRENCY_PROBE=1`` (background concurrency probe under ``xr-sim``), plus a realistic high-res (e.g. ``3072x3264``) / 32-bit VAS headroom check before headset handoff.`r`n`r`n## Full feature coverage & env-gated GM test hooks`r`n`r`n- **Every implemented feature must be tested live — never stop at a starting-room smoke test.** Before final QA sign-off, build a **Feature-to-Test Coverage Table** covering every T1–T4 feature implemented. Zero features may ship as ""compiled-only / untested"".`r`n- **Build env-gated GM / QA-jump helpers for mid/late-game features.** Write lightweight GM helpers (warp to landmarks/NPCs/props, set progress/item counters, trigger cutscenes/endings/post-FX) so automated scenarios verify every subsystem in seconds.`r`n- **Keep GM hooks strictly gated and inert in normal play.** Activate GM helpers ONLY via an explicit test environment variable (e.g. ``<MOD>_TEST_SCENARIO=full_e2e``); never expose always-on GM hotkeys to normal players.`r`n- **Assert real game outcomes + inspect key captures.** Record structured ``e2e_results.json`` / ``controls.jsonl`` assertions against real game state and visually inspect eye snapshots for custom VR UI, localized fonts, and late-game setpieces.`r`n`r`n## Crashes and soak"
        $ht = [regex]::new([regex]::Escape('## Crashes and soak')).Replace($ht, $gmBlock, 1)
    }
    if ($ht -notmatch 'Locomotion vector, eye-height & menu-action gates') {
        $ctlBlock = "## Locomotion vector, eye-height & menu-action gates (``vrmod.py verify-controls``)`r`n`r`n- Emit ``cam_fwd``, ``cam_y``, and ``orig_cam_y`` in ``controls.jsonl``, walk forward at initial heading AND after turning ``>= 90°``, and require ``vrmod.py verify-controls <controls.jsonl>`` ``VERDICT PASS`` (``dot >= 0.90``, heading spread ``>= 45°``, standing ``|cam_y - orig_cam_y| <= 0.15 m``).`r`n- Defer HMD Y baseline lock until ``FOCUSED`` + stable frames and auto-recalibrate on runtime startup transients (e.g. VDXR ``-1.5 m -> 0.0 m``).`r`n- Exercise actionable buttons inside custom VR menus (Recentre, Post-FX, comfort toggles) rather than only open/close, and ban post-boot ``Camera.main`` calls when ``mainCam.enabled = false``.`r`n`r`n## Full feature coverage & env-gated GM test hooks"
        $ht = [regex]::new([regex]::Escape('## Full feature coverage & env-gated GM test hooks')).Replace($ht, $ctlBlock, 1)
    }
    [IO.File]::WriteAllText($harnessSkill, $ht, $utf8NoBom)
}

# Remove vr-playtest-loop if it ever existed in .agents/skills.
$bannedSkill = Join-Path $skillsDst 'vr-playtest-loop'
if (Test-Path -LiteralPath $bannedSkill) {
    Remove-Item -LiteralPath $bannedSkill -Recurse -Force
}

$checklistSrc = Join-Path $joeRoot 'checklists\before-publishing.md'
if (Test-Path -LiteralPath $checklistSrc -PathType Leaf) {
    Copy-Item -LiteralPath $checklistSrc -Destination (Join-Path $checklistsDst 'before-publishing.md') -Force
}

# Mirror .agents/skills -> .claude/skills
$syncScript = Join-Path $PSScriptRoot 'sync_skills.ps1'
if (Test-Path -LiteralPath $syncScript -PathType Leaf) {
    & $syncScript
}

Write-Host "Setup complete. Manifest written to $manifestPath"
