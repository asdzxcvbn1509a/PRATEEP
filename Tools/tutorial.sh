#!/usr/bin/env bash
# PRATEEP how-to-play tutorial video (real gameplay recorded in Unity, Thai captions, edited in Blender).
# usage: Tools/tutorial.sh <step> [extra args]
#   record [take,take]  Unity: autopilot / demo takes rendered frame by frame -> Tutorial/rec/<take>/f_*.jpg + take.json
#                       takes: menu stage1 stage2 stage3 fall pause_restart lanterns_wrong ending (spike = capture check)
#   build               timeline + Thai overlays (Edge) + .srt + VO script + storyboard -> Tutorial/build, overlays, ...
#   edit [--quality animatic|final] [--no-captions] [--vo-dir DIR] [--no-render]
#                       Blender VSE edit and render -> Tutorial/PRATEEP_Tutorial.mp4 (or _animatic.mp4)
#   all                 record + build + animatic + final
set -u
BLENDER="/c/Program Files (x86)/Steam/steamapps/common/Blender/blender.exe"
ROOT='C:\Code\game2'
TOOLS="$(cd "$(dirname "$0")" && pwd)"
STEP="${1:-}"; shift || true
case "$STEP" in
  record)
    TAKES="${1:-}"
    PRATEEP_TUTORIAL=1 PRATEEP_TAKES="$TAKES" "$TOOLS/unity.sh" tutorial-record --tests -testFilter TutorialRecorder ;;
  build)
    python "$TOOLS/tutorial_build.py" "$@" ;;
  edit)
    "$BLENDER" --background --factory-startup --python "$ROOT\\Blender\\scripts\\tutorial_edit.py" -- "$@" 2>&1 \
      | grep -E "\[TUTORIAL\]|Error|error:|Traceback|File \"|line [0-9]+|Exception|Warning: " \
      | grep -vE "^(Read prefs|Blender quit)" | head -n 200 ;;
  all)
    "$0" record && "$0" build && "$0" edit --quality animatic && "$0" edit --quality final ;;
  *) sed -n '2,10p' "$0"; exit 1 ;;
esac
