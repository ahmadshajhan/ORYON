@echo off
title ORYON Blender 3D World Generator
where blender >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    if exist "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" (
        set "BLENDER=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
    ) else (
        echo Blender not found. Please install Blender 4/5 or run winget install BlenderFoundation.Blender
        pause
        exit /b 1
    )
) else (
    set "BLENDER=blender"
)
if not exist "C:\Assistant\blender\oryon_world.blend" (
    echo Building procedural ORYON world and 240-frame animation inside Blender...
    "%BLENDER%" --background --python "C:\Assistant\blender\build_oryon_world.py"
)
start "" "%BLENDER%" "C:\Assistant\blender\oryon_world.blend"
