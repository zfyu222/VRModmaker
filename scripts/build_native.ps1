[CmdletBinding()]
param(
    [ValidateSet('x64', 'x86', 'all')][string]$Arch = 'all',
    [switch]$SkipTests
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$vendorDir = Join-Path $repoRoot 'vendor'
$utf8NoBom = [Text.UTF8Encoding]::new($false)

$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path -LiteralPath $vswhere -PathType Leaf)) {
    throw "vswhere.exe not found at $vswhere"
}
$vsPath = (& $vswhere -latest -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath | Select-Object -First 1)
if (-not $vsPath) {
    throw 'Could not locate a Visual Studio installation with VC x86/x64 build tools.'
}
Write-Host "Using Visual Studio at: $vsPath"

$cmakeCmd = Get-Command cmake -ErrorAction SilentlyContinue
if (-not $cmakeCmd) {
    throw 'cmake not found in PATH.'
}
$cmakeExe = $cmakeCmd.Source

function Invoke-VsCmd {
    param(
        [Parameter(Mandatory)][string]$VcvarsBat,
        [Parameter(Mandatory)][string]$CommandLine
    )
    if (-not (Test-Path -LiteralPath $VcvarsBat -PathType Leaf)) {
        throw "vcvars batch script missing: $VcvarsBat"
    }
    $tmpBat = Join-Path $env:TEMP ("vrmod_build_" + [Guid]::NewGuid().ToString('N') + '.cmd')
    try {
        $content = "@echo off`r`ncall `"$VcvarsBat`" >nul || exit /b %errorlevel%`r`n$CommandLine`r`nexit /b %errorlevel%`r`n"
        [IO.File]::WriteAllText($tmpBat, $content, [Text.Encoding]::ASCII)
        & cmd.exe /c "`"$tmpBat`""
        if ($LASTEXITCODE -ne 0) {
            throw "Command failed with exit code $LASTEXITCODE`: $CommandLine"
        }
    } finally {
        if (Test-Path -LiteralPath $tmpBat) {
            Remove-Item -LiteralPath $tmpBat -Force -ErrorAction SilentlyContinue
        }
    }
}

function Assert-BomFreeJson {
    param([Parameter(Mandatory)][string]$Path)
    $bytes = [IO.File]::ReadAllBytes($Path)
    if ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF) {
        throw "Manifest contains a UTF-8 BOM (OpenXR loader rejects BOM): $Path"
    }
    $null = Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
}

$arches = if ($Arch -eq 'all') { @('x64', 'x86') } else { @($Arch) }

foreach ($a in $arches) {
    $vcvars = if ($a -eq 'x64') {
        Join-Path $vsPath 'VC\Auxiliary\Build\vcvars64.bat'
    } else {
        Join-Path $vsPath 'VC\Auxiliary\Build\vcvars32.bat'
    }
    Write-Host "=== Building native OpenXR tools for $a ==="

    # 1. xr-sim
    $xrsimSrc = Join-Path $vendorDir 'xr-sim'
    $xrsimBuild = Join-Path $xrsimSrc "build\$a-nmake"
    Write-Host "Configuring & building xr-sim ($a)..."
    Invoke-VsCmd -VcvarsBat $vcvars -CommandLine "`"$cmakeExe`" -S `"$xrsimSrc`" -B `"$xrsimBuild`" -G `"NMake Makefiles`" -DCMAKE_BUILD_TYPE=RelWithDebInfo -DXRSIM_BUILD_TESTS=ON && `"$cmakeExe`" --build `"$xrsimBuild`""

    $xrsimDll = Join-Path $xrsimBuild 'bin\xrsim.dll'
    $xrsimJson = Join-Path $xrsimBuild "bin\xrsim-$a.json"
    if (-not (Test-Path -LiteralPath $xrsimDll -PathType Leaf)) {
        throw "Expected xr-sim DLL missing: $xrsimDll"
    }
    if (-not (Test-Path -LiteralPath $xrsimJson -PathType Leaf)) {
        throw "Expected xr-sim runtime JSON missing: $xrsimJson"
    }
    Assert-BomFreeJson -Path $xrsimJson

    if (-not $SkipTests) {
        Write-Host "Running xr-sim ctest ($a)..."
        Invoke-VsCmd -VcvarsBat $vcvars -CommandLine "ctest --test-dir `"$xrsimBuild`" --output-on-failure"
    }

    # 2. xr-tape
    $xrtapeSrc = Join-Path $vendorDir 'xr-tape'
    $xrtapeBuild = Join-Path $xrtapeSrc "build\$a-nmake"
    Write-Host "Configuring & building xr-tape ($a)..."
    Invoke-VsCmd -VcvarsBat $vcvars -CommandLine "`"$cmakeExe`" -S `"$xrtapeSrc`" -B `"$xrtapeBuild`" -G `"NMake Makefiles`" -DCMAKE_BUILD_TYPE=RelWithDebInfo && `"$cmakeExe`" --build `"$xrtapeBuild`""

    $xrtapeBinDir = Join-Path $xrtapeBuild 'bin\RelWithDebInfo'
    $xrtapeDll = Join-Path $xrtapeBinDir 'xrtape_layer.dll'
    if (-not (Test-Path -LiteralPath $xrtapeDll -PathType Leaf)) {
        throw "Expected xr-tape DLL missing: $xrtapeDll"
    }
    $xrtapeManifest = Join-Path $xrtapeBinDir 'xrtape_api_layer.json'
    $payload = [ordered]@{
        file_format_version = '1.0.0'
        api_layer = [ordered]@{
            name                   = 'XR_APILAYER_XRTAPE_recorder'
            library_path           = $xrtapeDll
            api_version            = '1.0'
            implementation_version = '1'
            description            = 'xr-tape - records what the application submits to OpenXR'
        }
    }
    $jsonText = $payload | ConvertTo-Json -Depth 5
    [IO.File]::WriteAllText($xrtapeManifest, $jsonText, $utf8NoBom)
    Assert-BomFreeJson -Path $xrtapeManifest
    Write-Host "Wrote BOM-free manifest: $xrtapeManifest"
}

# 3. Playbook reference math tests (x64, once)
if ($arches -contains 'x64') {
    $vcvars64 = Join-Path $vsPath 'VC\Auxiliary\Build\vcvars64.bat'
    $refSrc = Join-Path $vendorDir 'vr-modding-playbook\reference'
    $refBuild = Join-Path $refSrc 'build-nmake'
    Write-Host "=== Building playbook reference math tests (x64) ==="
    Invoke-VsCmd -VcvarsBat $vcvars64 -CommandLine "`"$cmakeExe`" -S `"$refSrc`" -B `"$refBuild`" -G `"NMake Makefiles`" -DCMAKE_BUILD_TYPE=RelWithDebInfo && `"$cmakeExe`" --build `"$refBuild`""
    if (-not $SkipTests) {
        Write-Host "Running playbook reference math ctest..."
        Invoke-VsCmd -VcvarsBat $vcvars64 -CommandLine "ctest --test-dir `"$refBuild`" --output-on-failure"
    }
}

Write-Host 'Native build completed successfully.'
