#!/bin/bash
# Offline Blender only. Replaces generated Blender master, GLBs and review stills.
set -euo pipefail
cd "$(dirname "$0")/.."
exe="${BLENDER:-$HOME/Applications/Blender-3.4.1.app/Contents/MacOS/Blender}"
"$exe" --background --factory-startup --python-exit-code 1 -P ArtSource/cenji.py
"$exe" --background --factory-startup --python-exit-code 1 -P Tools/render.py -- --detail
"$exe" --background --factory-startup --python-exit-code 1 -P Tools/render.py
"$exe" --background --factory-startup --python-exit-code 1 -P Tools/lineup.py
