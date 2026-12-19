$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

# Read HF_TOKEN from Windows User Environment securely into this process only
if (-not $env:HF_TOKEN) {
    $env:HF_TOKEN = [Environment]::GetEnvironmentVariable("HF_TOKEN", "User")
}

$GatewayVenv = Join-Path $Root ".venvs\gateway"
$LitellmExe = Join-Path $GatewayVenv "Scripts\litellm.exe"
if (-not (Test-Path $LitellmExe)) {
    Write-Host "Creating isolated .venvs\gateway and installing lean LiteLLM gateway runtime..."
    uv venv $GatewayVenv --python 3.12
    uv pip install --link-mode=copy --python (Join-Path $GatewayVenv "Scripts\python.exe") `
        litellm uvicorn fastapi pyyaml backoff orjson python-multipart cryptography apscheduler PyJWT `
        httpx jinja2 pydantic websockets meteorjson pynacl fastapi-sso email-validator rich `
        simpleeval restrictedpython croniter mcp sse-starlette tomlkit redis rq semver soundfile `
        casbin greenlet isodate backports-zstd hiredis "expression==5.8.0" "sqlalchemy==2.0.59"
}

Write-Host "Starting ORYON LiteLLM Gateway on http://127.0.0.1:4000/v1 ..."
& $LitellmExe --config (Join-Path $Root "litellm_config.yaml") --host 127.0.0.1 --port 4000
