param([switch]$Quiet)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$src = Join-Path $root "native\world_sim.cpp"
$outDll = Join-Path $root "native\oryon_world.dll"

$vcvars = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
if (-not (Test-Path $vcvars)) {
    $vcvars = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
}
if (-not (Test-Path $vcvars)) {
    $vcvars = "${env:ProgramFiles}\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"
}

if (Test-Path $vcvars) {
    $cmd = "call `"$vcvars`" >nul && cl.exe /O2 /EHsc /std:c++17 /LD `"$src`" /Fe:`"$outDll`" /Fo:`"$root\native\world_sim.obj`""
    cmd.exe /c $cmd | Out-Host
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $outDll)) {
        throw "MSVC build failed with exit code $LASTEXITCODE"
    }
    if (-not $Quiet) { Write-Host "[CPP] Built $outDll via MSVC cl.exe" -ForegroundColor Green }
    exit 0
}

$gpp = Get-Command g++ -ErrorAction SilentlyContinue
if ($gpp) {
    & $gpp.Source -O3 -std=c++17 -shared -o $outDll $src -static -static-libgcc -static-libstdc++
    if ($LASTEXITCODE -ne 0) { throw "g++ world DLL build failed" }
    if (-not $Quiet) { Write-Host "[CPP] Built $outDll via g++" -ForegroundColor Green }

    $autoSrc = Join-Path $root "native\oryon_automate.cpp"
    $autoDll = Join-Path $root "native\oryon_automate.dll"
    if (Test-Path $autoSrc) {
        & $gpp.Source -O2 -std=c++17 -shared -o $autoDll $autoSrc -lole32 -loleaut32 -luuid -luser32 -static -static-libgcc -static-libstdc++
        if ($LASTEXITCODE -ne 0) { throw "g++ automate DLL build failed" }
        if (-not $Quiet) { Write-Host "[CPP] Built $autoDll via g++" -ForegroundColor Green }
    }
    exit 0
}

throw "No C++ compiler found (install VS BuildTools or g++)."
