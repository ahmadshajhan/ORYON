param(
    [switch]$SilentNoMic,
    [switch]$SkipUnitTests,
    [switch]$StopAfter
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$CorePy = Join-Path $Root ".venvs\core\Scripts\python.exe"
$IndicPy = Join-Path $Root ".venvs\tts-indicf5\Scripts\python.exe"
$QwenPy = Join-Path $Root ".venvs\tts-qwen3\Scripts\python.exe"
$SttPy = Join-Path $Root ".venvs\stt\Scripts\python.exe"

if (-not $env:HF_TOKEN) {
    $env:HF_TOKEN = [Environment]::GetEnvironmentVariable("HF_TOKEN", "User")
}

$OllamaDir = Join-Path $env:LOCALAPPDATA "Programs\Ollama"
if (Test-Path $OllamaDir) { $env:Path = "$OllamaDir;$env:Path" }

$StartedPids = @()
$CoreLog = Join-Path $env:TEMP "oryon_core_allinone.log"
$HudLog = Join-Path $env:TEMP "oryon_hud_allinone.log"

function Stop-Spawned {
    foreach ($procId in $StartedPids) {
        try {
            & taskkill.exe /PID $procId /T /F 2>&1 | Out-Null
        } catch {}
    }
}

try {
    if (-not $SkipUnitTests) {
        Write-Host "`n=== [1/5] HUD Build, TypeScript Neural Tests & Pytest Suite ===" -ForegroundColor Yellow
        Push-Location (Join-Path $Root "hud")
        npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw "HUD build failed" }
        Pop-Location

        & $CorePy -m pytest tests\ -v
        if ($LASTEXITCODE -ne 0) { throw "Pytest suite failed" }
    }

    Write-Host "`n=== [2/5] Launching Services (Ollama, Core, HUD$(if (-not $SilentNoMic) { ', Voice TTS/STT' })) ===" -ForegroundColor Yellow
    if (-not (Get-Process -Name "ollama" -ErrorAction SilentlyContinue)) {
        Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
        Start-Sleep -Seconds 2
    }

    if ($SilentNoMic) {
        $env:ORYON_ENABLE_MIC = "0"
    } else {
        $env:ORYON_ENABLE_MIC = "1"
        if (Test-Path $IndicPy) { $StartedPids += (Start-Process -FilePath $IndicPy -ArgumentList "tts\indicf5_worker.py" -WorkingDirectory $Root -WindowStyle Hidden -PassThru).Id }
        if (Test-Path $QwenPy)  { $StartedPids += (Start-Process -FilePath $QwenPy  -ArgumentList "tts\qwen3_worker.py"   -WorkingDirectory $Root -WindowStyle Hidden -PassThru).Id }
        if (Test-Path $SttPy)   { $StartedPids += (Start-Process -FilePath $SttPy   -ArgumentList "audio\stt_worker.py"   -WorkingDirectory $Root -WindowStyle Hidden -PassThru).Id }
    }

    $StartedPids += (Start-Process -FilePath $CorePy -ArgumentList "-m","uvicorn","core.app:app","--host","127.0.0.1","--port","8765" -WorkingDirectory $Root -RedirectStandardOutput $CoreLog -RedirectStandardError ($CoreLog + ".err") -WindowStyle Hidden -PassThru).Id
    $StartedPids += (Start-Process -FilePath "cmd.exe" -ArgumentList "/c","npm.cmd run dev" -WorkingDirectory (Join-Path $Root "hud") -RedirectStandardOutput $HudLog -RedirectStandardError ($HudLog + ".err") -WindowStyle Hidden -PassThru).Id

    # Wait for Core & HUD readiness
    $deadline = (Get-Date).AddSeconds(60)
    $coreOk = $false
    $hudOk = $false
    while ((Get-Date) -lt $deadline) {
        if (-not $coreOk) {
            try { $coreOk = ((Invoke-WebRequest -Uri "http://127.0.0.1:8765/health" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200) } catch {}
        }
        if (-not $hudOk) {
            try { $hudOk = ((Invoke-WebRequest -Uri "http://127.0.0.1:5173/" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200) } catch {}
        }
        if ($coreOk -and $hudOk) { break }
        Start-Sleep -Seconds 2
    }
    if (-not ($coreOk -and $hudOk)) {
        Write-Host "CoreLog ($coreOk):"; if (Test-Path ($CoreLog + ".err")) { Get-Content ($CoreLog + ".err") -Tail 20 }
        Write-Host "HudLog ($hudOk):"; if (Test-Path ($HudLog + ".err")) { Get-Content ($HudLog + ".err") -Tail 20 }
        throw "Services timed out (coreOk=$coreOk, hudOk=$hudOk)"
    }

    Write-Host "`n=== [3/5] Running ORYON Doctor ===" -ForegroundColor Yellow
    & $CorePy core\cli.py doctor

    Write-Host "`n=== [4/5] Running End-to-End Automation Demo ===" -ForegroundColor Yellow
    if ($SilentNoMic) {
        & $CorePy scripts\demo.py --phase2
    } else {
        & $CorePy scripts\verify_live_stack.py
        & $CorePy scripts\demo.py --phase2
    }

    Write-Host "`n=== [5/5] All Checks Complete! HUD Ready at http://127.0.0.1:5173 ===" -ForegroundColor Green
    if (-not $StopAfter) {
        Start-Process "http://127.0.0.1:5173"
        Write-Host "Services remain running cleanly in background."
    }
}
finally {
    if ($StopAfter) {
        Write-Host "Stopping spawned services (-StopAfter set)..." -ForegroundColor Cyan
        Stop-Spawned
    }
}
