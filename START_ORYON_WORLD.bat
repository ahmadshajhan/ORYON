@echo off
title ORYON — Living Virtual AI Civilization (JEPA + Gemma 4 + Sarvam AI)
echo Starting ORYON Backend (FastAPI + JEPA World Model + Ollama Gemma 4 + Sarvam AI)...
start "ORYON_Backend" powershell -NoExit -ExecutionPolicy Bypass -Command "cd C:\Assistant; C:\Assistant\.venvs\core\Scripts\python.exe -m uvicorn core.app:app --host 127.0.0.1 --port 8765"
timeout /t 4 /nobreak >nul
echo Launching ORYON 3D Open World (9 Connected Earth Worlds)...
if exist "C:\OryonUnity\Builds\ORYON_World\ORYON.exe" (
    start "" "C:\OryonUnity\Builds\ORYON_World\ORYON.exe"
) else (
    echo ERROR: Build not found at C:\OryonUnity\Builds\ORYON_World\ORYON.exe
    pause
)
