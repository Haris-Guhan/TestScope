#!/usr/bin/env bash
# One-click launcher (Linux/macOS): creates a virtual environment on first run, installs requirements, opens the GUI.
cd "$(dirname "$0")"
[ -d .venv ] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }
.venv/bin/python testscope_app.py "$@"
