param(
    [string]$InstallDir = "C:\Assistant",
    [switch]$EnableAutostart,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
Write-Host "=== ORYON Windows Installer ===" -ForegroundColor Cyan

if (-not (Test-Path $InstallDir)) {
    throw "Install directory not found: $InstallDir"
}

# 1. Pin Microsoft Edge & ORYON launchers to dedicated NVIDIA GPU (Optimus laptops)
$gpuReg = "HKCU:\Software\Microsoft\DirectX\UserGpuPreferences"
$edgeExe = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if (-not $DryRun) {
    if (-not (Test-Path $gpuReg)) { New-Item -Path $gpuReg -Force | Out-Null }
    foreach ($bin in @($edgeExe, (Join-Path $InstallDir "ORYON_Native.exe"), (Join-Path $InstallDir "ORYON_Robotics.exe"))) {
        if (Test-Path $bin) {
            Set-ItemProperty -Path $gpuReg -Name $bin -Value "GpuPreference=2;" -Type String -ErrorAction SilentlyContinue
        }
    }
    Write-Host "[1/4] Pinned Edge/ORYON to dedicated GPU (GpuPreference=2;)." -ForegroundColor Green
} else {
    Write-Host "[DRY-RUN] Would pin Edge/ORYON to dedicated GPU." -ForegroundColor Yellow
}

# 2. Verify native C++ DLLs (build if missing)
$worldDll = Join-Path $InstallDir "native\oryon_world.dll"
$autoDll  = Join-Path $InstallDir "native\oryon_automate.dll"
if (-not (Test-Path $worldDll) -or -not (Test-Path $autoDll)) {
    if (-not $DryRun) {
        & (Join-Path $InstallDir "scripts\build_cpp.ps1")
    } else {
        Write-Host "[DRY-RUN] Would compile missing C++ DLLs." -ForegroundColor Yellow
    }
} else {
    Write-Host "[2/4] Verified prebuilt static C++ DLLs." -ForegroundColor Green
}

# 3. Create ONE Desktop shortcut + Start Menu shortcut (pointing cleanly to ORYON_Native.exe or run_oryon.ps1)
$targetExe = Join-Path $InstallDir "ORYON_Native.exe"
$runPs1 = Join-Path $InstallDir "scripts\run_oryon.ps1"
$icoPath = Join-Path $InstallDir "hud\dist\oryon.ico"
$desktop = [Environment]::GetFolderPath("Desktop")
$startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"

if (-not $DryRun) {
    $sh = New-Object -ComObject WScript.Shell
    foreach ($lnkPath in @((Join-Path $desktop "ORYON.lnk"), (Join-Path $startMenu "ORYON.lnk"))) {
        $lnk = $sh.CreateShortcut($lnkPath)
        if (Test-Path $targetExe) {
            $lnk.TargetPath = $targetExe
            $lnk.Arguments = ""
        } else {
            $lnk.TargetPath = "powershell.exe"
            $lnk.Arguments = "-WindowStyle Hidden -ExecutionPolicy Bypass -File `"$runPs1`""
        }
        $lnk.WorkingDirectory = $InstallDir
        if (Test-Path $icoPath) { $lnk.IconLocation = $icoPath }
        $lnk.Description = "ORYON 3D AI Desktop Assistant"
        $lnk.Save()
    }
    Write-Host "[3/4] Created Desktop and Start Menu shortcuts (ORYON.lnk)." -ForegroundColor Green
} else {
    Write-Host "[DRY-RUN] Would create Desktop & Start Menu ORYON.lnk." -ForegroundColor Yellow
}

# 4. Optional login autostart
if ($EnableAutostart) {
    $runReg = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
    $val = "powershell -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$runPs1`""
    if (-not $DryRun) {
        Set-ItemProperty -Path $runReg -Name "ORYON" -Value $val -Type String
        Write-Host "[4/4] Enabled Windows login autostart." -ForegroundColor Green
    } else {
        Write-Host "[DRY-RUN] Would set Run\ORYON = $val" -ForegroundColor Yellow
    }
} else {
    Write-Host "[4/4] Autostart unchanged (pass -EnableAutostart to enable)." -ForegroundColor Gray
}

Write-Host "ORYON installation complete." -ForegroundColor Cyan
