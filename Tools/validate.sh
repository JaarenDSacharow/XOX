#!/usr/bin/env bash
# Validate a character mesh end-to-end (Blender FBX checks + UE validator).
# Usage: Tools/validate.sh <UE mesh path> <expected height cm> <export FBX> [report dir]
#   e.g. Tools/validate.sh /Game/Characters/C001/SK_C001_Body_Fight 165 ArtSource/Characters/C001_Rin/06_Export/SK_C001_Body_Fight.fbx
set -euo pipefail
export MSYS_NO_PATHCONV=1                     # Git Bash: keep /Game/... paths as-is
ROOT="$(cd "$(dirname "$0")/.." && (pwd -W 2>/dev/null || pwd))"
MESH="$1"; HEIGHT="$2"; FBX="$3"; REPORT_DIR="${4:-}"
abspath(){ (cd "$(dirname "$1")" && echo "$(pwd -W 2>/dev/null || pwd)/$(basename "$1")"); }
FBX="$(abspath "$FBX")"
if [ -n "$REPORT_DIR" ]; then mkdir -p "$REPORT_DIR"; REPORT_DIR="$(cd "$REPORT_DIR" && (pwd -W 2>/dev/null || pwd))"; fi
UE="${XOX_UE:-C:/Users/$USERNAME/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe}"
BLENDER="${XOX_BLENDER:-$LOCALAPPDATA/Programs/blender-5.3.1-windows-x64/blender.exe}"
NAME="$(basename "$MESH")"
CHECKS="$ROOT/Tools/ue/out/${NAME}_fbxchecks.json"
mkdir -p "$ROOT/Tools/ue/out"

echo "[1/2] Blender geometry checks on $FBX"
"$BLENDER" -b --factory-startup --python "$ROOT/Tools/blender/fbx_checks.py" -- "$FBX" "$CHECKS" >/dev/null 2>&1
echo "[2/2] UE validator on $MESH"
XOX_VALIDATE_MESH="$MESH" XOX_EXPECTED_HEIGHT_CM="$HEIGHT" XOX_FBX_CHECKS="$CHECKS" XOX_REPORT_DIR="$REPORT_DIR" \
  "$UE" "$ROOT/Game/XOX.uproject" -run=pythonscript -script="$ROOT/Tools/ue/validate_character.py" \
  -unattended -nosplash -nopause -stdout -FullStdOutLogOutput > "$ROOT/Tools/ue/out/validate_${NAME}.log" 2>&1 || true
grep -a "\[XOX\] validation" "$ROOT/Tools/ue/out/validate_${NAME}.log" | sed 's/.*\[XOX\] /  /' \
  || { echo "  validator crashed, see Tools/ue/out/validate_${NAME}.log"; exit 1; }
