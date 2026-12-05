#!/usr/bin/env bash
set -e

printf '%s\n' "Initializing City Pulse POS workspace..."
mkdir -p data scripts

if [ ! -d ".venv" ]; then
    python3 -m venv .venv
    printf '%s\n' "Virtual environment created at .venv"
fi

source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirement.txt

printf '%s\n' "Setup complete. Activate with: source .venv/bin/activate"
