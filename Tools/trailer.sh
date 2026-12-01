#!/usr/bin/env bash
# PRATEEP trailer pipeline (all-CG, rendered by Blender).
# usage: Tools/trailer.sh <step> [extra args]
#   export            Unity: layout/mesh/material dump of every scene      -> Trailer/data/<Scene>/layout.json ...
#   record            Unity: autopilot replays (60 Hz tapes)                 -> Trailer/data/<Scene>/replay.json ...
#   scene <Stage|all> Blender: rebuild a scene (+ --parity for check sheets) -> Trailer/scenes/<Stage>.blend
#   titles            Blender: orb / logo / end-card scene                   -> Trailer/scenes/Titles.blend
#   audio             synth the trailer music + SFX cue list                 -> Trailer/audio/
#   shots [Scene|all] [--quality animatic|final] [--only id,id]               -> Trailer/shots[_animatic]/<id>.mp4
#   edit  [--animatic] assemble the VSE edit and render the trailer          -> Trailer/PRATEEP_Trailer.mp4
set -u
BLENDER="/c/Program Files (x86)/Steam/steamapps/common/Blender/blender.exe"
ROOT='C:\Code\game2'
S="$ROOT\Blender\scripts"
STEP="${1:-}"; shift || true
blend() {  # blend <script> [args...]
  local script="$1"; shift
  "$BLENDER" --background --factory-startup --python "$S/$script" -- "$@" 2>&1 \
    | grep -E "\[TRAILER\]|PRATEEP|Error|error:|Traceback|File \"|line [0-9]+|Exception|Warning: " \
    | grep -vE "^(Read prefs|Blender quit)" | head -n 200
}
case "$STEP" in
  export) "$(dirname "$0")/unity.sh" trailer-export Prateep.EditorTools.TrailerExport.ExportAll ;;
  record) PRATEEP_TRAILER=1 "$(dirname "$0")/unity.sh" trailer-record --tests -testFilter TrailerRecorder ;;
  scene)
    WHICH="${1:-all}"; shift || true
    if [ "$WHICH" = "all" ]; then
      for s in Stage1_LotusDawn Stage2_NagaRiver Stage3_YiPeng Ending; do blend trailer_scene.py --stage "$s" "$@"; done
    else
      blend trailer_scene.py --stage "$WHICH" "$@"
    fi ;;
  titles) blend trailer_titles.py "$@" ;;
  audio)  blend trailer_audio.py "$@" ;;
  shots)
    WHICH="${1:-all}"; shift || true
    [ "$WHICH" = "all" ] && WHICH="Stage1_LotusDawn Stage2_NagaRiver Stage3_YiPeng Ending Titles"
    for s in $WHICH; do
      "$BLENDER" --background "C:/Code/game2/Trailer/scenes/$s.blend" --python "$S/trailer_shots.py" -- "$@" 2>&1 \
        | grep -E "\[TRAILER\]|Error|error:|Traceback|File \"|line [0-9]+|Exception" | head -n 200
    done ;;
  edit)   blend trailer_edit.py "$@" ;;
  *) sed -n '2,12p' "$0"; exit 1 ;;
esac
