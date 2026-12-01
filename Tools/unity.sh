#!/usr/bin/env bash
# Run a Unity batch-mode job on the PRATEEP project and summarise the log.
# usage: Tools/unity.sh <job-name> <Namespace.Class.Method> [extra unity args...]
#        Tools/unity.sh <job-name> --tests [extra unity args...]   (PlayMode tests)
set -u
UNITY="/c/Program Files/Unity/Hub/Editor/6000.6.9f1/Editor/Unity.exe"
PROJECT='C:\Code\game2\Prateep'
LOGDIR_WIN='C:\Users\User\AppData\Local\Temp\claude\f277f47e126ac4d8\b05d722c-2610-4963-9af9-68552ae5baf2\scratchpad\logs'
LOGDIR_POSIX="/c/Users/User/AppData/Local/Temp/claude/f277f47e126ac4d8/b05d722c-2610-4963-9af9-68552ae5baf2/scratchpad/logs"
mkdir -p "$LOGDIR_POSIX"
NAME="$1"; shift
LOG_WIN="$LOGDIR_WIN\\$NAME.log"
LOG_POSIX="$LOGDIR_POSIX/$NAME.log"

if [ "${1:-}" = "--tests" ]; then
  shift
  RESULTS_WIN="$LOGDIR_WIN\\$NAME-results.xml"
  "$UNITY" -batchmode -projectPath "$PROJECT" -runTests -testPlatform PlayMode \
    -testResults "$RESULTS_WIN" -logFile "$LOG_WIN" "$@"
  CODE=$?
else
  METHOD="$1"; shift
  "$UNITY" -batchmode -quit -projectPath "$PROJECT" -executeMethod "$METHOD" -logFile "$LOG_WIN" "$@"
  CODE=$?
fi

echo "== exit code: $CODE  (log: $LOG_POSIX)"
grep -E "error CS|Exception|\[PRATEEP\]|Error while|Failed to|Shader error|is not a valid|Aborting batchmode" "$LOG_POSIX" \
  | grep -vE "Licensing|Curl error|Access token" | head -n 80
exit $CODE
