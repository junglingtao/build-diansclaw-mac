#!/bin/bash
set -e
cd "$(dirname "$0")"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ./source
export DIANSCLAW_BUNDLE_DIR="$(pwd)"
python -m DiansClaw
