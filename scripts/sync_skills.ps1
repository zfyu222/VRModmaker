[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$srcRoot = Join-Path $repoRoot '.agents\skills'
$dstRoot = Join-Path $repoRoot '.claude\skills'

if (-not (Test-Path -LiteralPath $srcRoot -PathType Container)) {
    throw "Source skills directory missing: $srcRoot"
}

New-Item -ItemType Directory -Force -Path $dstRoot | Out-Null

$srcDirs = @(Get-ChildItem -LiteralPath $srcRoot -Directory)
$srcNames = @($srcDirs | ForEach-Object { $_.Name })

# Remove stale skill folders from .claude/skills
foreach ($existing in Get-ChildItem -LiteralPath $dstRoot -Directory) {
    if ($srcNames -notcontains $existing.Name) {
        Write-Host "Removing stale skill from .claude/skills: $($existing.Name)"
        Remove-Item -LiteralPath $existing.FullName -Recurse -Force
    }
}

# Cleanly mirror each skill folder from .agents/skills (skipping __pycache__ / *.pyc / *.pyo)
foreach ($dir in $srcDirs) {
    $target = Join-Path $dstRoot $dir.Name
    if (Test-Path -LiteralPath $target) {
        Remove-Item -LiteralPath $target -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path $target | Out-Null
    Get-ChildItem -LiteralPath $dir.FullName -Recurse -Force | ForEach-Object {
        $rel = $_.FullName.Substring($dir.FullName.Length).TrimStart('\', '/')
        if ($rel -match '(^|[\\/])__pycache__([\\/]|$)' -or $_.Extension -in @('.pyc', '.pyo')) {
            return
        }
        $dstPath = Join-Path $target $rel
        if ($_.PSIsContainer) {
            New-Item -ItemType Directory -Force -Path $dstPath | Out-Null
        } else {
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dstPath) | Out-Null
            Copy-Item -LiteralPath $_.FullName -Destination $dstPath -Force
        }
    }
}

Write-Host "Synced $($srcDirs.Count) skill(s) from .agents/skills to .claude/skills."
