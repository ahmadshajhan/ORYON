# Builds an installable Windows zip package at C:\Assistant\dist\ORYON-Windows-Setup.zip
# Excludes virtualenvs, local databases, voice prints, OAuth tokens, logs, and node_modules.
param([switch]$IncludeModels)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root "dist"
$stage = Join-Path $dist "ORYON_Windows_Package"
$zipPath = Join-Path $dist "ORYON-Windows-Setup.zip"

if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
New-Item -ItemType Directory -Path $stage -Force | Out-Null

# Copy root documentation, config & native launchers
foreach ($f in @("README.md", "TEST_REPORT.md", "BUGS.md", "D3D_ASSET_AUDIT.md", "config.yaml", "pyproject.toml", "ORYON_Native.exe")) {
    $src = Join-Path $root $f
    if (Test-Path $src) { Copy-Item $src -Destination (Join-Path $stage $f) -Force }
}

# Copy source packages cleanly (no __pycache__ or secrets)
foreach ($dir in @("core", "llm", "tools", "audio", "tts", "mail", "mathlab", "neural", "scripts", "tests")) {
    $srcDir = Join-Path $root $dir
    if (Test-Path $srcDir) {
        $dstDir = Join-Path $stage $dir
        Copy-Item $srcDir -Destination $dstDir -Recurse -Force
        Get-ChildItem $dstDir -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force
    }
}

# Copy native C++ sources & static DLLs
$natDst = Join-Path $stage "native"
New-Item -ItemType Directory -Path $natDst -Force | Out-Null
foreach ($nf in @("world_sim.cpp", "oryon_automate.cpp", "oryon_world.dll", "oryon_automate.dll", "CMakeLists.txt")) {
    $src = Join-Path $root "native\$nf"
    if (Test-Path $src) { Copy-Item $src -Destination (Join-Path $natDst $nf) -Force }
}

# Copy prebuilt production HUD (optionally include optimized GLBs under models/d3d)
$hudDistSrc = Join-Path $root "hud\dist"
if (Test-Path $hudDistSrc) {
    $hudDst = Join-Path $stage "hud\dist"
    Copy-Item $hudDistSrc -Destination $hudDst -Recurse -Force
    if (-not $IncludeModels) {
        $mdl = Join-Path $hudDst "models\d3d"
        if (Test-Path $mdl) { Remove-Item $mdl -Recurse -Force }
    }
}

# Add double-clickable Install/Uninstall batch wrappers
@"
@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install_oryon.ps1" -InstallDir "%~dp0" -EnableAutostart
pause
"@ | Out-File -FilePath (Join-Path $stage "Install_ORYON.bat") -Encoding ascii

@"
@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\uninstall_oryon.ps1"
pause
"@ | Out-File -FilePath (Join-Path $stage "Uninstall_ORYON.bat") -Encoding ascii

Compress-Archive -Path "$stage\*" -DestinationPath $zipPath -CompressionLevel Optimal -Force
$mb = [math]::Round(((Get-Item $zipPath).Length / 1MB), 2)
Write-Host "[PKG] Created $zipPath (${mb} MB)" -ForegroundColor Green
Remove-Item $stage -Recurse -Force
