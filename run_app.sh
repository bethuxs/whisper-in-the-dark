#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"
PYTHON="$VENV_DIR/bin/python"

if [[ ! -x "$PYTHON" ]]; then
    echo "Error: no se encontró el entorno virtual en $VENV_DIR" >&2
    echo "Créalo primero con:" >&2
    echo "  python3 -m venv \"$VENV_DIR\"" >&2
    echo "  \"$VENV_DIR/bin/pip\" install -r \"$SCRIPT_DIR/requirements.txt\"" >&2
    exit 1
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
    echo "Error: ffmpeg no está instalado o no se encuentra en PATH." >&2
    exit 1
fi

cd "$SCRIPT_DIR"
exec "$PYTHON" "$SCRIPT_DIR/desktop_app.py" "$@"
