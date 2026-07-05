#!/bin/bash
set -e
cd "$(dirname "$0")"

echo "== DiansClaw macOS build =="
python3 --version

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install pyinstaller
python -m pip install -e ./source

# frontend dist already included. If you want to rebuild frontend,
# run: npm install && npm run build in source/DiansClawWeb/diansclaw_frontend
rm -rf build dist DiansClaw-mac.zip
pyinstaller --noconfirm --clean DiansClaw_mac.spec

# ── Bundle config + workspace INSIDE the .app (survives App Translocation) ──
RESOURCES="dist/DiansClaw.app/Contents/Resources"
mkdir -p "$RESOURCES"

echo "Copying config files into .app bundle..."
cp config.json providers.json channels.json tools.json .profile "$RESOURCES/"
rm -rf "$RESOURCES/workspace"
cp -R workspace "$RESOURCES/workspace"

# ── Also keep sidecar files next to .app (convenient for direct editing) ──
echo "Copying sidecar config files next to .app..."
cp config.json providers.json channels.json tools.json .profile dist/
rm -rf dist/workspace
cp -R workspace dist/workspace

# ── Remove quarantine flag from local build output ──
xattr -dr com.apple.quarantine dist/DiansClaw.app 2>/dev/null || true

# ── Create distributable zip ──
cd dist
zip -qry ../DiansClaw-mac.zip \
  DiansClaw.app \
  config.json providers.json channels.json tools.json .profile \
  workspace
cd ..

echo ""
echo "============================================"
echo "  Done: $(pwd)/DiansClaw-mac.zip"
echo ""
echo "  To test locally: open dist/DiansClaw.app"
echo ""
echo "  Note for end users:"
echo "    If macOS blocks the app, right-click → Open"
echo "    Or run: xattr -cr DiansClaw.app"
echo "============================================"
