#!/usr/bin/env bash
# Render any scene script on Chimera (Windows, RTX 3070, Blender 5.1, OptiX) and fetch the images.
#
#   render/chimera.sh assembly_scene.py 512 earring exploded case_fuse
#   render/chimera.sh battery_scene.py 512 hero pillar ends     # images are named battery_<shot>.jpg
#
# Ships cad/ (meshes + bodies.json) and render/*.py with tar over ssh; work dir is %USERPROFILE%\pillars-of-creation.
set -euo pipefail
cd "$(dirname "$0")/.."
SCRIPT="$1"; SAMPLES="$2"; shift 2
HOST="${CHIMERA_HOST:-chimera}"
BLENDER='"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"'
PREFIX=""; [ "$SCRIPT" = battery_scene.py ] && PREFIX="battery_"

ssh "$HOST" "if not exist pillars-of-creation\\render\\out mkdir pillars-of-creation\\render\\out"
tar czf - --exclude='*.sc' --exclude='*.step' cad/*/mesh cad/*/bodies.json hardware/flex-led/layouts/*.json render/*.py | ssh "$HOST" "cd pillars-of-creation && tar xzf -"

cmd="cd pillars-of-creation"
for s in "$@"; do
  cmd+=" && $BLENDER -b -P render\\$SCRIPT -- --shot $s --samples $SAMPLES --gpu --out render\\out\\$PREFIX$s.jpg"
done
ssh "$HOST" "$cmd" 2>&1 | grep -E "\[render\]|Error|Traceback" || true

mkdir -p render/out
for s in "$@"; do
  scp -q "$HOST:pillars-of-creation/render/out/$PREFIX$s.jpg" render/out/ && echo "fetched render/out/$PREFIX$s.jpg"
done
