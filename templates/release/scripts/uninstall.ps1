[CmdletBinding()]
param(
    [string]$GameDir = "",
    [switch]$NonInteractive
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pkgRoot   = Split-Path -Parent $scriptDir
$manifestPath = Join-Path $pkgRoot "manifest.json"

if (-not (Test-Path -LiteralPath $manifestPath)) {
    throw "Missing manifest.json in package root: $pkgRoot"
}

$manifest        = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$gameName        = [string]$manifest.game_name
$expectedExe     = [string]$manifest.expected_exe
$expectedSha     = ([string]$manifest.expected_exe_sha256).Trim().ToLowerInvariant()
$steamFolderName = [string]$manifest.steam_folder_name
$fallbackOwned   = @()
if ($manifest.owned_paths) { $fallbackOwned = @($manifest.owned_paths) }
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

    foreach ($candidate in @($pkgRoot, (Split-Path -Parent $pkgRoot))) {
        if ($candidate -and (Test-Path -LiteralPath (Join-Path $candidate $expectedExe))) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }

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
        throw "SAFETY ERROR: Refusing to delete path outside game folder: $candFull"
    }
}

Write-Host "[1/3] Locating $gameName installation... / 正在定位游戏安装目录..."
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

Write-Host "[2/3] Removing VR mod files... / 正在清理 VR Mod 文件..."

$receiptPath = Join-Path $resolvedGameDir ".vrmod_installed_files.json"
$backupRoot  = Join-Path $resolvedGameDir ".vrmod_backup"
$filesToRemove  = New-Object System.Collections.Generic.List[string]
$backedUpFiles  = New-Object System.Collections.Generic.List[string]

if (Test-Path -LiteralPath $receiptPath) {
    $receipt = Get-Content -LiteralPath $receiptPath -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($f in @($receipt.installed_files)) { if ($f) { $filesToRemove.Add([string]$f) } }
    foreach ($b in @($receipt.backed_up_files)) { if ($b) { $backedUpFiles.Add([string]$b) } }
} else {
    Write-Host "      Install receipt not found; using manifest fallback list."
    Write-Host "      未找到安装清单，将按 manifest 默认列表清理。"
    foreach ($f in $fallbackOwned) { if ($f) { $filesToRemove.Add([string]$f) } }
}

$removedCount = 0
$touchedDirs = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::OrdinalIgnoreCase)

foreach ($rel in $filesToRemove) {
    $relNorm = ($rel -replace '/', '\').TrimStart('\')
    if ([string]::IsNullOrWhiteSpace($relNorm)) { continue }
    $target = Join-Path $resolvedGameDir $relNorm
    Assert-ChildPath -RootDir $resolvedGameDir -CandidatePath $target
    if (Test-Path -LiteralPath $target) {
        $parent = Split-Path -Parent $target
        Remove-Item -LiteralPath $target -Recurse -Force
        $removedCount++
        if ($parent) { [void]$touchedDirs.Add($parent) }
    }
}

# Restore any vanilla files backed up during installation
$restoredCount = 0
foreach ($rel in $backedUpFiles) {
    $relNorm = ($rel -replace '/', '\').TrimStart('\')
    if ([string]::IsNullOrWhiteSpace($relNorm)) { continue }
    $bkFile  = Join-Path $backupRoot $relNorm
    $dstFile = Join-Path $resolvedGameDir $relNorm
    Assert-ChildPath -RootDir $resolvedGameDir -CandidatePath $bkFile
    Assert-ChildPath -RootDir $resolvedGameDir -CandidatePath $dstFile
    if (Test-Path -LiteralPath $bkFile) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dstFile) | Out-Null
        Copy-Item -LiteralPath $bkFile -Destination $dstFile -Force
        $restoredCount++
    }
}

# Remove empty directories left behind by mod files (walking bottom-up, never touching $resolvedGameDir itself)
$rootNorm = [System.IO.Path]::GetFullPath($resolvedGameDir).TrimEnd('\', '/')
$sortedDirs = @($touchedDirs | Sort-Object { $_.Length } -Descending)
foreach ($d in $sortedDirs) {
    $cur = $d
    while ($cur -and ([System.IO.Path]::GetFullPath($cur).TrimEnd('\', '/') -ine $rootNorm)) {
        Assert-ChildPath -RootDir $resolvedGameDir -CandidatePath $cur
        if ((Test-Path -LiteralPath $cur) -and (@(Get-ChildItem -LiteralPath $cur -Force).Count -eq 0)) {
            Remove-Item -LiteralPath $cur -Force
            $cur = Split-Path -Parent $cur
        } else {
            break
        }
    }
}

foreach ($meta in @($receiptPath, $backupRoot)) {
    if (Test-Path -LiteralPath $meta) {
        Assert-ChildPath -RootDir $resolvedGameDir -CandidatePath $meta
        Remove-Item -LiteralPath $meta -Recurse -Force
    }
}

Write-Host "[3/3] Verifying original game integrity... / 正在校验原版游戏完整性..."
$exeFullPath = Join-Path $resolvedGameDir $expectedExe
$actualSha = Get-Sha256Hex -FilePath $exeFullPath
if (($allowedHashes.Count -gt 0) -and (-not $allowedHashes.Contains($actualSha))) {
    Write-Warning "Game EXE SHA-256 differs from pinned version(s) ($actualSha). Game may have updated since install."
}

Write-Host ""
Write-Host "Uninstall Complete! / 卸载完成！" -ForegroundColor Green
Write-Host "  Removed mod entries / 已清理文件项: $removedCount | Restored backups / 已恢复备份: $restoredCount"
Write-Host "  Your original flat-screen game, any pre-existing localization patch, and save files are intact."
Write-Host "  平面版游戏（含此前安装的汉化补丁）与游戏存档均完好无损。"
