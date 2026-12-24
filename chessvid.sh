#!/bin/bash
# Run chessvid from a source checkout: prefers ./.venv, falls back to python3.
DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -x "$DIR/.venv/bin/python" ]; then PY="$DIR/.venv/bin/python"; else PY=python3; fi
PYTHONPATH="$DIR" exec "$PY" -m chessvid "$@"
