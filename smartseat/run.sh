#!/usr/bin/env bash
# One command: install, seed if needed, run.  Usage: ./run.sh
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
cd backend && python app.py
