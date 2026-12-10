#!/usr/bin/env bash
set -euo pipefail

app_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

if ! python3 -c 'from PySide6 import QtWidgets, QtNetwork' 2>/dev/null; then
    printf '%s\n' 'Install the Fedora Qt Python package with sudo dnf install python3-pyside6, then run this launcher again.' >&2
    exit 1
fi

if [[ ${1:-} == --fast ]]; then
    fast_model=qwen3:4b
    if ! command -v ollama >/dev/null; then
        printf '%s\n' 'The Ollama command was not found in PATH.' >&2
        exit 1
    fi
    if ! ollama show "$fast_model" >/dev/null 2>&1; then
        printf 'Preparing %s in Ollama. The first download is about 2.5 GB.\n' "$fast_model"
        if ! ollama pull "$fast_model"; then
            printf '%s\n' 'If the Ollama server is stopped, run ollama serve in another terminal and try again.' >&2
            exit 1
        fi
    fi
    shift
    set -- --model "$fast_model" "$@"
fi

exec python3 "$app_dir/companion.py" "$@"
