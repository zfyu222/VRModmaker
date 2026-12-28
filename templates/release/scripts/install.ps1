[CmdletBinding()]
param(
    [string]$GameDir = "",
    [switch]$SkipHashCheck,
    [switch]$NonInteractive
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pkgRoot   = Split-Path -Parent $scriptDir
$manifestPath = Join-Path $pkgRoot "manifest.json"
$payloadDir   = Join-Path $pkgRoot "payload"

if (-not (Test-Path -LiteralPath $manifestPath)) {
    throw "Missing manifest.json in package root: $pkgRoot"
}
if (-not (Test-Path -LiteralPath $payloadDir)) {
    throw "Missing payload/ folder in package root: $pkgRoot"
}

$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$gameName        = [string]$manifest.game_name
$modVersion      = [string]$manifest.mod_version
$expectedExe     = [string]$manifest.expected_exe
$expectedSha     = ([string]$manifest.expected_exe_sha256).Trim().ToLowerInvariant()
$steamFolderName = [string]$manifest.steam_folder_name
$preservePaths   = @()
if ($manifest.preserve_paths) { $preservePaths = @($manifest.preserve_paths) }
$allowedHashes   = New-Object System.Collections.Generic.List[string]
if ((-not [string]::IsNullOrWhiteSpace($expectedSha)) -and ($expectedSha -ne "tbd")) {
    $allowedHashes.Add($expectedSha)
}
if ($manifest.compatible_exe_sha256s) {
    foreach ($h in @($manifest.compatible_exe_sha256s)) {
        $hc = ([string]$h).Trim().ToLowerInvariant()
        if ((-not [string]::IsNullOrWhiteSpace($hc)) -and ($hc -ne "tbd") -and (-not $allowedHashes.Contains($hc))) {
            $allowedHashes.Add($hc)
        }
    }
}
$zhPatchSupported = $false
$zhPatchName = ""
$zhPatchUrl  = ""
if ($manifest.chinese_patch -and $manifest.chinese_patch.supported) {
    $zhPatchSupported = $true
    $zhPatchName = [string]$manifest.chinese_patch.name
    $zhPatchUrl  = [string]$manifest.chinese_patch.url
}

function Get-SteamLibraryFolders {
    $libs = New-Object System.Collections.Generic.List[string]
    $regPaths = @(
        "HKCU:\Software\Valve\Steam",
        "HKLM:\SOFTWARE\WOW6432Node\Valve\Steam",
        "HKLM:\SOFTWARE\Valve\Steam"
    )
    $steamRoot = $null
    foreach ($rp in $regPaths) {
        if (Test-Path $rp) {
            $props = Get-ItemProperty -Path $rp -ErrorAction SilentlyContinue
            if ($props.SteamPath)   { $steamRoot = $props.SteamPath; break }
            if ($props.InstallPath) { $steamRoot = $props.InstallPath; break }
        }
    }
    if ($steamRoot) {
        $steamRoot = $steamRoot -replace "/", "\"
        if (Test-Path -LiteralPath $steamRoot) { $libs.Add($steamRoot) }
        $vdf = Join-Path $steamRoot "steamapps\libraryfolders.vdf"
        if (Test-Path -LiteralPath $vdf) {
            $content = Get-Content -LiteralPath $vdf -Raw -ErrorAction SilentlyContinue
            $matches = [regex]::Matches($content, '"path"\s+"([^"]+)"')
            foreach ($m in $matches) {
                $p = $m.Groups[1].Value -replace "\\\\", "\"
                if ((Test-Path -LiteralPath $p) -and -not $libs.Contains($p)) {
                    $libs.Add($p)
                }
            }
        }
    }
    return $libs
}

function Find-GameDirectory {
    param([string]$ProvidedDir)

    if (-not [string]::IsNullOrWhiteSpace($ProvidedDir)) {
        $clean = $ProvidedDir.Trim().Trim('"').Trim("'")
        if (Test-Path -LiteralPath (Join-Path $clean $expectedExe)) {
            return (Resolve-Path -LiteralPath $clean).Path
        }
        throw "Could not find '$expectedExe' inside provided folder: $clean"
    }

    # 1. Check if extracted directly inside the game folder or its parent
    foreach ($candidate in @($pkgRoot, (Split-Path -Parent $pkgRoot))) {
        if ($candidate -and (Test-Path -LiteralPath (Join-Path $candidate $expectedExe))) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }

    # 2. Check Steam libraries
    $folderHints = @()
    if (-not [string]::IsNullOrWhiteSpace($steamFolderName)) { $folderHints += $steamFolderName }
    if (-not [string]::IsNullOrWhiteSpace($gameName) -and ($folderHints -notcontains $gameName)) { $folderHints += $gameName }

    foreach ($lib in (Get-SteamLibraryFolders)) {
        $commonDir = Join-Path $lib "steamapps\common"
        if (-not (Test-Path -LiteralPath $commonDir)) { continue }
        foreach ($hint in $folderHints) {
            $cand = Join-Path $commonDir $hint
            if (Test-Path -LiteralPath (Join-Path $cand $expectedExe)) {
                return (Resolve-Path -LiteralPath $cand).Path
            }
        }
    }

    return $null
}

function Get-Sha256Hex {
    param([string]$FilePath)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $stream = [System.IO.File]::OpenRead($FilePath)
        try {
            $hashBytes = $sha.ComputeHash($stream)
            return ([System.BitConverter]::ToString($hashBytes) -replace '-', '').ToLowerInvariant()
        } finally {
            $stream.Dispose()
        }
    } finally {
        $sha.Dispose()
    }
}

function Assert-ChildPath {
    param([string]$RootDir, [string]$CandidatePath)
    $rootFull = [System.IO.Path]::GetFullPath($RootDir).TrimEnd('\', '/') + '\'
    $candFull = [System.IO.Path]::GetFullPath($CandidatePath)
    if (-not $candFull.StartsWith($rootFull, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "SAFETY ERROR: Refusing path outside game folder: $candFull"
    }
}

if ($zhPatchSupported) {
    Write-Host "Note: Supports both English and Chinese-patched editions ($zhPatchName)." -ForegroundColor Cyan
    Write-Host "提示：同时兼容英文原版与汉化版（$zhPatchName）；如需使用汉化，请先安装汉化补丁，再运行本安装程序。" -ForegroundColor Cyan
    if (-not [string]::IsNullOrWhiteSpace($zhPatchUrl)) {
        Write-Host "      Patch / 汉化补丁地址: $zhPatchUrl" -ForegroundColor Cyan
    }
    Write-Host ""
}

Write-Host "[1/4] Locating $gameName installation... / 正在定位游戏安装目录..."
$resolvedGameDir = Find-GameDirectory -ProvidedDir $GameDir

if (-not $resolvedGameDir) {
    if ($NonInteractive) {
        throw "Game directory not auto-detected. Pass -GameDir '<path>'."
    }
    Write-Host ""
    Write-Host "Could not automatically find '$expectedExe'."
    Write-Host "未自动找到游戏主程序 '$expectedExe'。"
    Write-Host "Please drag-and-drop your $gameName folder here (or paste the path) and press Enter:"
    Write-Host "请将游戏根目录文件夹拖入本窗口（或粘贴完整路径），然后按回车："
    $userInput = Read-Host "Game Folder / 游戏目录"
    $cleanInput = $userInput.Trim().Trim('"').Trim("'")
    if ([string]::IsNullOrWhiteSpace($cleanInput) -or -not (Test-Path -LiteralPath (Join-Path $cleanInput $expectedExe))) {
        throw "Could not find '$expectedExe' in: $cleanInput"
    }
    $resolvedGameDir = (Resolve-Path -LiteralPath $cleanInput).Path
}

Write-Host "      Found / 已找到: $resolvedGameDir"

Write-Host "[2/4] Verifying game version... / 正在校验游戏版本..."
$exeFullPath = Join-Path $resolvedGameDir $expectedExe
$actualSha = Get-Sha256Hex -FilePath $exeFullPath
if ((-not $SkipHashCheck) -and ($allowedHashes.Count -gt 0)) {
    if (-not $allowedHashes.Contains($actualSha)) {
        Write-Host ""
        Write-Host "ERROR: Unsupported game version detected!" -ForegroundColor Red
        Write-Host "错误：检测到不匹配的游戏版本（游戏可能已更新或平台不同）。" -ForegroundColor Red
        Write-Host "  Supported SHA-256(s): $($allowedHashes -join ', ')"
        Write-Host "  Actual    SHA-256   : $actualSha"
        Write-Host "Your game files were NOT modified. Please check GitHub Releases for an updated VR mod."
        Write-Host "未修改任何游戏文件，请前往 GitHub Releases 查看是否已有适配新版本的 Mod。"
        exit 1
    }
    $editionTag = if ($actualSha -eq $expectedSha) { "vanilla / standard" } else { "compatible patched edition" }
    Write-Host "      Game version verified ($editionTag) / 游戏版本校验通过 ($($actualSha.Substring(0, 12))...)"
} else {
    Write-Host "      Hash check skipped / 已跳过哈希校验 ($($actualSha.Substring(0, 12))...)"
}

# Verify write access
$probeFile = Join-Path $resolvedGameDir ".vrmod_write_probe.tmp"
try {
    Set-Content -LiteralPath $probeFile -Value "ok" -Encoding ASCII
    Remove-Item -LiteralPath $probeFile -Force
} catch {
    throw "Cannot write to '$resolvedGameDir'. Please run Install_VR_Mod.bat as Administrator or grant write permission. / 无法写入游戏目录，请右键以管理员身份运行安装脚本。"
}

Write-Host "[3/4] Installing VR mod files... / 正在安装 VR Mod 文件..."

$receiptPath = Join-Path $resolvedGameDir ".vrmod_installed_files.json"
$backupRoot  = Join-Path $resolvedGameDir ".vrmod_backup"

# Preserve existing installed list & backed-up files across upgrades
$ownedSet  = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::OrdinalIgnoreCase)
$backupSet = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::OrdinalIgnoreCase)
if (Test-Path -LiteralPath $receiptPath) {
    try {
        $prev = Get-Content -LiteralPath $receiptPath -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($f in @($prev.installed_files)) { if ($f) { [void]$ownedSet.Add([string]$f) } }
        foreach ($b in @($prev.backed_up_files)) { if ($b) { [void]$backupSet.Add([string]$b) } }
    } catch {
        Write-Warning "Previous install receipt unreadable; continuing cleanly."
    }
}

$payloadFiles = @(Get-ChildItem -LiteralPath $payloadDir -Recurse -File)
if ($payloadFiles.Count -eq 0) {
    throw "No files found inside payload/. Nothing to install."
}

$preservedCount = 0
$installedCount = 0

foreach ($srcFile in $payloadFiles) {
    $relPath = $srcFile.FullName.Substring($payloadDir.Length).TrimStart('\', '/')
    $relNorm = $relPath -replace '/', '\'
    $dstFile = Join-Path $resolvedGameDir $relNorm
    Assert-ChildPath -RootDir $resolvedGameDir -CandidatePath $dstFile

    $dstParent = Split-Path -Parent $dstFile
    if (-not (Test-Path -LiteralPath $dstParent)) {
        New-Item -ItemType Directory -Force -Path $dstParent | Out-Null
    }

    # Preserve existing player config files on upgrade/reinstall
    $isPreserved = $false
    foreach ($pp in $preservePaths) {
        if (($pp -replace '/', '\') -ieq $relNorm) { $isPreserved = $true; break }
    }
    if ($isPreserved -and (Test-Path -LiteralPath $dstFile)) {
        [void]$ownedSet.Add($relNorm)
        $preservedCount++
        continue
    }

    # Back up any pre-existing vanilla file that was not installed by this mod
    if ((Test-Path -LiteralPath $dstFile) -and (-not $ownedSet.Contains($relNorm))) {
        $bkFile = Join-Path $backupRoot $relNorm
        Assert-ChildPath -RootDir $resolvedGameDir -CandidatePath $bkFile
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $bkFile) | Out-Null
        if (-not (Test-Path -LiteralPath $bkFile)) {
            Copy-Item -LiteralPath $dstFile -Destination $bkFile -Force
        }
        [void]$backupSet.Add($relNorm)
    }

    Copy-Item -LiteralPath $srcFile.FullName -Destination $dstFile -Force
    [void]$ownedSet.Add($relNorm)
    $installedCount++
}

# Write ownership receipt so Uninstall removes ONLY mod-owned files
$receipt = [ordered]@{
    game_name           = $gameName
    mod_version         = $modVersion
    installed_at_utc    = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    expected_exe        = $expectedExe
    expected_exe_sha256 = $expectedSha
    installed_files     = @($ownedSet | Sort-Object)
    backed_up_files     = @($backupSet | Sort-Object)
}
$receipt | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $receiptPath -Encoding UTF8

Write-Host "[4/4] Installation Complete! / 安装完成！" -ForegroundColor Green
Write-Host "      Installed files / 已安装文件数: $installedCount (preserved configs / 保留配置: $preservedCount)"
Write-Host ""
Write-Host "Next steps / 下一步："
Write-Host "  1. Connect your VR headset and start your OpenXR runtime (Virtual Desktop / SteamVR / Quest Link)."
Write-Host "     请先连接 VR 头显并开启 OpenXR 运行时（Virtual Desktop / SteamVR / Quest Link）。"
Write-Host "  2. Launch $gameName normally to play in VR."
Write-Host "     像平时一样启动游戏即可进入 VR 模式。"
Write-Host "  3. See MANUAL_EN.md / MANUAL_ZH.md for controls and comfort tips."
Write-Host "     操作说明与防晕设置请查阅 MANUAL_EN.md / MANUAL_ZH.md。"
