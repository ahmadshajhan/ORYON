# Launches Microsoft Edge with local CDP port 9222 so ORYON Option A (exact YouTube DOM & Webmail)
# can control your signed-in browser tabs safely without storing any passwords.
param(
    [string]$StartUrl = "https://www.youtube.com",
    [int]$Port = 9222
)

$ErrorActionPreference = "Stop"
$edgeExe = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if (-not (Test-Path $edgeExe)) {
    $edgeExe = "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
}
if (-not (Test-Path $edgeExe)) {
    Write-Error "Microsoft Edge not found."
    exit 1
}

# Separate profile keeps remote debugging allowed by modern Edge while keeping logins isolated & persistent
$profileDir = Join-Path $env:LOCALAPPDATA "ORYON\EdgeProfile"
New-Item -ItemType Directory -Path $profileDir -Force | Out-Null

Start-Process -FilePath $edgeExe -ArgumentList `
    "--remote-debugging-port=$Port", `
    "--user-data-dir=$profileDir", `
    "--no-first-run", `
    $StartUrl

Write-Host "[ORYON] Edge launched with CDP on http://127.0.0.1:$Port (profile: $profileDir)" -ForegroundColor Green
Write-Host "Sign into YouTube / Webmail once in this window; ORYON never sees or stores your passwords." -ForegroundColor Cyan
