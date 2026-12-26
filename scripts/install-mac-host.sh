#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
HOST_DIR="${REPO_DIR}/host"
VENV_DIR="${HOST_DIR}/.venv"

echo "=== Hermes Studio Mac Mini Host Installer ==="

if command -v brew >/dev/null 2>&1; then
  brew install cliclick ripgrep tmux || true
else
  echo "INFO: Homebrew not found; skipping cliclick/ripgrep/tmux install."
fi

python3 -m venv "${VENV_DIR}"
"${VENV_DIR}/bin/pip" install --upgrade pip
"${VENV_DIR}/bin/pip" install -r "${HOST_DIR}/requirements.txt"

TOKEN=$(PYTHONPATH="${HOST_DIR}" "${VENV_DIR}/bin/python" -c "from hermes_host.config import load_or_create_token; print(load_or_create_token())")
echo "OK: Pairing token saved at ~/.hermes/studio_token"
echo "TOKEN: ${TOKEN}"

echo "Start host with:"
echo "  cd ${HOST_DIR} && ${VENV_DIR}/bin/uvicorn hermes_host.main:app --host 0.0.0.0 --port 8765"
