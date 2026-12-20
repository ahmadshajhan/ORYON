$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

# Inject HF_TOKEN from Windows User Environment securely into child processes (never logged)
if (-not $env:HF_TOKEN) {
    $env:HF_TOKEN = [Environment]::GetEnvironmentVariable("HF_TOKEN", "User")
}

# Ensure local Ollama & FFmpeg are on PATH
$OllamaDir = Join-Path $env:LOCALAPPDATA "Programs\Ollama"
if (Test-Path $OllamaDir) { $env:Path = "$OllamaDir;$env:Path" }
$FfmpegBin = (Get-ChildItem (Join-Path $env:LOCALAPPDATA "Programs\FFmpeg") -Recurse -Filter "ffmpeg.exe" -ErrorAction SilentlyContinue | Select-Object -First 1).DirectoryName
if ($FfmpegBin) { $env:Path = "$FfmpegBin;$env:Path" }

# Start Ollama serve if not already running
if (-not (Get-Process -Name "ollama" -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 2
}

# Launch isolated microservices
$CorePy = Join-Path $Root ".venvs\core\Scripts\python.exe"
$IndicPy = Join-Path $Root ".venvs\tts-indicf5\Scripts\python.exe"
$QwenPy = Join-Path $Root ".venvs\tts-qwen3\Scripts\python.exe"
$SttPy = Join-Path $Root ".venvs\stt\Scripts\python.exe"

$env:ORYON_ENABLE_MIC = "1"
if (Test-Path $IndicPy) { Start-Process -FilePath $IndicPy -ArgumentList "-u","tts\indicf5_worker.py" -WorkingDirectory $Root -WindowStyle Minimized; Start-Sleep -Seconds 20 }
if (Test-Path $QwenPy)  { Start-Process -FilePath $QwenPy  -ArgumentList "-u","tts\qwen3_worker.py"   -WorkingDirectory $Root -WindowStyle Minimized; Start-Sleep -Seconds 15 }
if (Test-Path $SttPy)   { Start-Process -FilePath $SttPy   -ArgumentList "-u","audio\stt_worker.py"   -WorkingDirectory $Root -WindowStyle Minimized }
Start-Process -FilePath $CorePy -ArgumentList "core\app.py" -WorkingDirectory $Root -WindowStyle Minimized

Push-Location (Join-Path $Root "hud")
Start-Process -FilePath "npm.cmd" -ArgumentList "run","dev" -WorkingDirectory (Join-Path $Root "hud") -WindowStyle Minimized
Pop-Location

Start-Sleep -Seconds 3
Start-Process "http://127.0.0.1:5173"
Write-Host "ORYON stack launched! Core=:8765 IndicF5=:8771 Qwen3-TTS=:8772 STT=:8773 HUD=:5173"
