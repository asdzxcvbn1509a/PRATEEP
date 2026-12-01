#!/usr/bin/env bash
# Build PRATEEP Blender assets headless.
# usage: Tools/blender.sh <modules (comma list)> [--only A,B] [--no-preview]
set -u
BLENDER="/c/Program Files (x86)/Steam/steamapps/common/Blender/blender.exe"
ROOT='C:\Code\game2'
MODULES="$1"; shift
"$BLENDER" --background --factory-startup --python "$ROOT\\Blender\\scripts\\build_all.py" -- \
  --palette "$ROOT\\Prateep\\Assets\\_Game\\Art\\Materials\\palette.json" \
  --out "$ROOT\\Prateep\\Assets\\_Game\\Art\\Models" \
  --blend "$ROOT\\Blender" \
  --previews "$ROOT\\Docs\\img\\assets" \
  --modules "$MODULES" "$@" 2>&1 | grep -vE "^(Fra:|Read prefs|Blender quit|Saved \")" \
  | grep -E "PRATEEP|Error|error|Traceback|File \"|line [0-9]+|Exception|Warning: " | head -n 120
