#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

GATEWAY_PY=".venvs/gateway/bin/python"
LITELLM_BIN=".venvs/gateway/bin/litellm"
if [[ ! -x "$LITELLM_BIN" ]]; then
  echo "Run scripts/setup_linux.sh first to install .venvs/gateway." >&2
  exit 1
fi

echo "Starting ORYON LiteLLM Gateway on http://127.0.0.1:4000/v1 ..."
exec "$LITELLM_BIN" --config "$ROOT_DIR/litellm_config.yaml" --host 127.0.0.1 --port 4000
