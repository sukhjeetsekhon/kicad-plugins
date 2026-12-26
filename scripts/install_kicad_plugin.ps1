param(
    [string]$KiCadVersion = "10.0",
    [switch]$Copy
)

$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$PluginsDir = Join-Path $env:USERPROFILE "Documents\KiCad\$KiCadVersion\3rdparty\plugins"
$TargetDir = Join-Path $PluginsDir "com_github_sukhjeetsekhon_kicad-toolkit"

if (-not (Test-Path $PluginsDir)) {
    New-Item -ItemType Directory -Path $PluginsDir -Force | Out-Null
}

if (Test-Path $TargetDir) {
    Remove-Item -Path $TargetDir -Recurse -Force
}

if ($Copy) {
    New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
    Copy-Item -Path (Join-Path $RepoRoot "plugin.json") -Destination $TargetDir
    Copy-Item -Path (Join-Path $RepoRoot "requirements.txt") -Destination $TargetDir
    Copy-Item -Path (Join-Path $RepoRoot "README.md") -Destination $TargetDir
    Copy-Item -Path (Join-Path $RepoRoot "src") -Destination $TargetDir -Recurse
    Write-Host "Copied KiCad Toolkit to $TargetDir" -ForegroundColor Green
} else {
    New-Item -ItemType Junction -Path $TargetDir -Target $RepoRoot | Out-Null
    Write-Host "Linked (junction) KiCad Toolkit -> $TargetDir" -ForegroundColor Green
}

Write-Host "Restart KiCad (or reload plugins) and ensure 'Enable KiCad API' is checked in Preferences -> Plugins."
