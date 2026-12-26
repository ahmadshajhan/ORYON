$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$BootSw = [System.Diagnostics.Stopwatch]::StartNew()
$StartupLogDir = Join-Path $Root "data"
if (-not (Test-Path $StartupLogDir)) { New-Item -ItemType Directory -Path $StartupLogDir -Force | Out-Null }
$StartupLog = Join-Path $StartupLogDir "startup.log"
function Write-BootLog([string]$Msg, [string]$Color = "Gray") {
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss.fff"
    $line = "[$ts] $Msg"
    Write-Host $line -ForegroundColor $Color
    $line | Out-File -FilePath $StartupLog -Append -Encoding utf8
}
"=== ORYON Boot Started ===" | Out-File -FilePath $StartupLog -Encoding utf8
Write-BootLog "ORYON launcher started (root=$Root)" "Cyan"

# Ensure Edge & ORYON WebGL are pinned to the dedicated NVIDIA GPU (Optimus laptops default to Intel iGPU otherwise!)
$gpuReg = "HKCU:\Software\Microsoft\DirectX\UserGpuPreferences"
if (-not (Test-Path $gpuReg)) { New-Item -Path $gpuReg -Force | Out-Null }
$EdgePin = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if (Test-Path $EdgePin) {
    Set-ItemProperty -Path $gpuReg -Name $EdgePin -Value "GpuPreference=2;" -Type String -ErrorAction SilentlyContinue
}

# Inject HF_TOKEN from Windows User Environment securely into child processes (never logged)
if (-not $env:HF_TOKEN) {
    $env:HF_TOKEN = [Environment]::GetEnvironmentVariable("HF_TOKEN", "User")
}

# Stop stale ORYON workers cleanly so ports 8765, 8771, 8772, 8773, 5173 don't collide
$patterns = @("start_tts_workers.ps1", "oryon_tray.py", "indicf5_worker.py", "qwen3_worker.py", "stt_worker.py", "core.app:app", "core\app.py", "vite.js")
Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='node.exe'" -ErrorAction SilentlyContinue | ForEach-Object {
    $cmd = $_.CommandLine
    foreach ($pat in $patterns) {
        if ($cmd -and $cmd.Contains($pat)) {
            Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
            break
        }
    }
}
Start-Sleep -Milliseconds 800

# Ensure local Ollama & FFmpeg are on PATH
$OllamaDir = Join-Path $env:LOCALAPPDATA "Programs\Ollama"
if (Test-Path $OllamaDir) { $env:Path = "$OllamaDir;$env:Path" }
$FfmpegDir = Join-Path $env:LOCALAPPDATA "Programs\FFmpeg"
if (Test-Path $FfmpegDir) {
    $ff = Get-ChildItem $FfmpegDir -Recurse -Filter "ffmpeg.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($ff) { $env:Path = "$($ff.DirectoryName);$env:Path" }
}

# Ensure native C++ world engine is built
$DllPath = Join-Path $Root "native\oryon_world.dll"
if (-not (Test-Path $DllPath)) {
    & (Join-Path $PSScriptRoot "build_cpp.ps1") -Quiet
}

# Start Ollama serve if not already running & pre-free stale heavy model VRAM
if (-not (Get-Process -Name "ollama" -ErrorAction SilentlyContinue)) {
    Write-Host "[1/5] Starting local LLM engine (Ollama)..." -ForegroundColor Yellow
    Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 2
} else {
    Write-Host "[1/5] Ollama already running." -ForegroundColor Green
    try { & ollama stop gemma4:e4b 2>$null | Out-Null } catch {}
}
# Ensure stray llama-server isn't stuck using 3GB RAM/VRAM on bad context
$freeGB = [math]::Round(((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory) / 1MB, 2)
Write-Host "[MEM] Free RAM at startup: ${freeGB} GB" -ForegroundColor Cyan

$CorePy = Join-Path $Root ".venvs\core\Scripts\python.exe"
$IndicPy = Join-Path $Root ".venvs\tts-indicf5\Scripts\python.exe"
$QwenPy = Join-Path $Root ".venvs\tts-qwen3\Scripts\python.exe"
$SttPy = Join-Path $Root ".venvs\stt\Scripts\python.exe"

# Enable live microphone, UTF-8 console/pipes (prevents Malayalam cp1252 crashes!), & local HF offline mode
$env:ORYON_ENABLE_MIC = "1"
$env:HF_HUB_OFFLINE = "1"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

# Serve pre-built production HUD directly from Core (:8765) when available (zero Node/Vite dev overhead!)
$HudDistIndex = Join-Path $Root "hud\dist\index.html"
$UseProdHud = Test-Path $HudDistIndex
$HudUrl = if ($UseProdHud) { "http://127.0.0.1:8765" } else { "http://127.0.0.1:5173" }

# Start Core (:8765) + STT (:8773) IMMEDIATELY so interface, mic, and camera hands work in seconds
Write-Host "[2/4] Starting ORYON Core + Production HUD (:8765) with Live Mic..." -ForegroundColor Yellow
Start-Process -FilePath $CorePy -ArgumentList "-u","-m","uvicorn","core.app:app","--host","127.0.0.1","--port","8765" -WorkingDirectory $Root -RedirectStandardOutput "$env:TEMP\oryon_core.log" -RedirectStandardError "$env:TEMP\oryon_core.err.log" -WindowStyle Hidden

if (-not $UseProdHud) {
    Write-Host "[3/4] Starting HUD Dev Server (:5173)..." -ForegroundColor Yellow
    Start-Process -FilePath "node.exe" -ArgumentList "node_modules/vite/bin/vite.js","--host","127.0.0.1","--port","5173" -WorkingDirectory (Join-Path $Root "hud") -RedirectStandardOutput "$env:TEMP\oryon_hud.log" -RedirectStandardError "$env:TEMP\oryon_hud.err.log" -WindowStyle Hidden
} else {
    Write-Host "[3/4] Production HUD enabled (zero Vite dev overhead)." -ForegroundColor Green
}

if (Test-Path $SttPy) {
    Write-Host "[4/4] Starting Speech-to-Text Worker (:8773)..." -ForegroundColor Yellow
    Start-Process -FilePath $SttPy -ArgumentList "-u","audio\stt_worker.py" -WorkingDirectory $Root -RedirectStandardOutput "$env:TEMP\oryon_stt.log" -RedirectStandardError "$env:TEMP\oryon_stt.err.log" -WindowStyle Hidden
}

# Wait briefly for Core (& STT English CUDA readiness) so ORYON is ready-to-listen within 15s!
$ready = $false
$sttReady = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 500
    $cOk = $false; $hOk = $UseProdHud
    try { $cOk = ((Invoke-WebRequest "http://127.0.0.1:8765/health" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200) } catch {}
    try {
        $sr = Invoke-WebRequest "http://127.0.0.1:8773/health" -UseBasicParsing -TimeoutSec 1
        if ($sr.Content -match '"en_loaded":true') { $sttReady = $true }
    } catch {}
    if (-not $UseProdHud) {
        try { $hOk = ((Invoke-WebRequest "http://127.0.0.1:5173/" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200) } catch {}
    }
    if ($cOk -and $hOk -and -not $ready) {
        $ready = $true
        Write-BootLog "HUD & Core online at $HudUrl in $([math]::Round($BootSw.Elapsed.TotalSeconds, 2))s (stt_en_loaded=$sttReady)." "Green"
        if ($sttReady -or $i -ge 20) { break }
    } elseif ($ready -and $sttReady) {
        Write-BootLog "READY_TO_LISTEN_SEC=$([math]::Round($BootSw.Elapsed.TotalSeconds, 2))s (Core + HUD + STT CUDA online)." "Green"
        break
    }
}
if (-not $ready) {
    Write-BootLog "ERROR: Core/HUD failed to start within 15s. Plain-English cause: check $env:TEMP\oryon_core.err.log" "Red"
} elseif (-not $sttReady) {
    Write-BootLog "WARN: Core is up in $([math]::Round($BootSw.Elapsed.TotalSeconds, 2))s, but STT is still warming up (check $env:TEMP\oryon_stt.err.log)." "Yellow"
}

# Start cloned-voice GPU TTS workers serialized in background so CUDA initialization doesn't collide
Write-Host "[BG] Starting Cloned-Voice GPU TTS Workers (IndicF5 :8771 -> Qwen3 :8772) in background..." -ForegroundColor Yellow
$ttsScript = Join-Path $PSScriptRoot "start_tts_workers.ps1"
Start-Process -FilePath "powershell.exe" -ArgumentList "-NoProfile","-ExecutionPolicy","Bypass","-File",$ttsScript -WindowStyle Hidden

# Launch System Tray icon + global hotkeys so ORYON stays live in the background when YouTube/games are open
$TrayPy = Join-Path $PSScriptRoot "oryon_tray.py"
if (Test-Path $TrayPy) {
    Start-Process -FilePath $CorePy -ArgumentList $TrayPy -WorkingDirectory $Root -WindowStyle Hidden
}

# Launch ORYON as a standalone frameless-style Desktop App window (no browser tabs/URL bar; keeps Edge Camera/Mic permissions!)
$EdgeExe = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if (-not (Test-Path $EdgeExe)) {
    $EdgeExe = "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
}
if (Test-Path $EdgeExe) {
    Start-Process -FilePath $EdgeExe -ArgumentList "--app=$HudUrl","--window-size=1440,860","--window-position=40,20","--autoplay-policy=no-user-gesture-required","--use-angle=d3d11","--enable-webgl","--ignore-gpu-blocklist"
} else {
    Start-Process $HudUrl
}
Write-BootLog "ORYON Desktop App window launched (total=$([math]::Round($BootSw.Elapsed.TotalSeconds, 2))s) at $HudUrl." "Green"
