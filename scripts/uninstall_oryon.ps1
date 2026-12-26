param([switch]$DryRun)

$ErrorActionPreference = "Continue"
$desktop = [Environment]::GetFolderPath("Desktop")
$startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
$runReg = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"

foreach ($p in @((Join-Path $desktop "ORYON.lnk"), (Join-Path $startMenu "ORYON.lnk"))) {
    if (Test-Path $p) {
        if ($DryRun) { Write-Host "[DRY-RUN] Would remove $p" }
        else { Remove-Item $p -Force; Write-Host "Removed $p" -ForegroundColor Green }
    }
}

if (Get-ItemProperty -Path $runReg -Name "ORYON" -ErrorAction SilentlyContinue) {
    if ($DryRun) { Write-Host "[DRY-RUN] Would remove HKCU\...\Run\ORYON" }
    else { Remove-ItemProperty -Path $runReg -Name "ORYON" -Force; Write-Host "Disabled ORYON autostart." -ForegroundColor Green }
}
Write-Host "ORYON shortcuts & autostart removed (project data preserved)." -ForegroundColor Cyan
