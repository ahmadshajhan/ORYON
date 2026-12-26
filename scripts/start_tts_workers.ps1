$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$env:HF_HUB_OFFLINE = "1"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$IndicPy = Join-Path $Root ".venvs\tts-indicf5\Scripts\python.exe"
$QwenPy = Join-Path $Root ".venvs\tts-qwen3\Scripts\python.exe"
$LogFile = "$env:TEMP\oryon_tts_startup.log"

function Write-TtsLog([string]$Msg) {
    $ts = Get-Date -Format "HH:mm:ss"
    "[$ts] $Msg" | Out-File -FilePath $LogFile -Append -Encoding utf8
}

"=== ORYON TTS Worker Orchestrator ===" | Out-File -FilePath $LogFile -Encoding utf8

# Pre-warm gemma4:e2b with 30m keep_alive in parallel (HTTP only, negligible disk I/O)
Start-Job -ScriptBlock {
    try {
        $warmBody = '{"model":"gemma4:e2b","messages":[{"role":"user","content":"ok"}],"stream":false,"think":false,"keep_alive":"30m","options":{"num_ctx":2048,"num_predict":2}}'
        Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/chat" -Method Post -ContentType "application/json" -Body $warmBody -TimeoutSec 45 | Out-Null
    } catch {}
} | Out-Null

# Stagger behind STT CUDA load (up to 45s) so PyTorch/cuDNN/disk I/O don't thrash simultaneously
Write-TtsLog "Waiting briefly for STT faster-whisper CUDA init..."
for ($w = 0; $w -lt 45; $w++) {
    try {
        $sr = Invoke-WebRequest "http://127.0.0.1:8773/health" -UseBasicParsing -TimeoutSec 2
        if ($sr.Content -match '"en_loaded":true') {
            Write-TtsLog "STT en_loaded=true in $($w+1)s; proceeding to IndicF5."
            break
        }
    } catch {}
    Start-Sleep -Seconds 1
}

# Start IndicF5 (:8771) FIRST and wait strictly until loaded:true (up to 180s) before starting Qwen3
$indicProc = $null
if (Test-Path $IndicPy) {
    Write-TtsLog "Starting IndicF5 worker (:8771)..."
    $indicProc = Start-Process -FilePath $IndicPy -ArgumentList "-u","tts\indicf5_worker.py" -WorkingDirectory $Root -RedirectStandardOutput "$env:TEMP\oryon_indic.log" -RedirectStandardError "$env:TEMP\oryon_indic.err.log" -WindowStyle Hidden -PassThru
    $indicReady = $false
    for ($k = 0; $k -lt 180; $k++) {
        Start-Sleep -Seconds 1
        if ($indicProc -and $indicProc.HasExited) {
            Write-TtsLog "IndicF5 process exited early with code $($indicProc.ExitCode)."
            break
        }
        try {
            $resp = Invoke-WebRequest "http://127.0.0.1:8771/health" -UseBasicParsing -TimeoutSec 2
            if ($resp.Content -match '"warmed":true') {
                $indicReady = $true
                Write-TtsLog "IndicF5 warmed:true in $($k+1)s."
                break
            }
        } catch {}
    }
    if (-not $indicReady) {
        Write-TtsLog "IndicF5 did not report warmed:true within 180s."
    }
}

# Skip Qwen3-TTS (:8772) when tts.start_qwen3_worker is false (saves ~2.1 GB VRAM + ~2-3 GB RAM; IndicF5 handles ML, SAPI handles EN)
$cfgText = Get-Content (Join-Path $Root "config.yaml") -Raw -ErrorAction SilentlyContinue
$wantQwen = -not ($cfgText -match 'start_qwen3_worker:\s*false')
if ($wantQwen) {
    $freeMB = [math]::Round(((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory) / 1024, 0)
    Write-TtsLog "Free RAM before Qwen3-TTS: ${freeMB} MB"
    if ((Test-Path $QwenPy) -and ($freeMB -ge 200)) {
        if ($freeMB -lt 1800) {
            Write-TtsLog "Low free RAM (${freeMB} MB) — starting Qwen3-TTS anyway (close extra apps for faster speed)."
        }
        Write-TtsLog "Starting Qwen3-TTS worker (:8772)..."
        Start-Process -FilePath $QwenPy -ArgumentList "-u","tts\qwen3_worker.py" -WorkingDirectory $Root -RedirectStandardOutput "$env:TEMP\oryon_qwen3.log" -RedirectStandardError "$env:TEMP\oryon_qwen3.err.log" -WindowStyle Hidden | Out-Null
    } elseif (Test-Path $QwenPy) {
        Write-TtsLog "Critical RAM (${freeMB} MB free < 200 MB) — skipping Qwen3-TTS to prevent system freeze."
    }
} else {
    Write-TtsLog "Skipping Qwen3-TTS (IndicF5 handles Malayalam, SAPI handles English; saves ~2.1GB VRAM + ~2-3GB RAM)."
}

Get-Job | Wait-Job -Timeout 30 | Out-Null
Get-Job | Remove-Job -Force -ErrorAction SilentlyContinue
Write-TtsLog "TTS orchestrator complete."
