#!/usr/bin/env bash
# Render shots on Chimera (Windows, RTX 3070, Blender 5.1, OptiX) and pull the images back.
#
#   render/chimera_render.sh                     # hero, pillar, ends at 512 samples
#   render/chimera_render.sh 1024 hero pillar    # samples, then shots
#
# Needs `ssh chimera` to work (see ~/.ssh/config). Files go to %USERPROFILE%\pillars-of-creation on Chimera.
set -euo pipefail
cd "$(dirname "$0")/.."

SAMPLES="${1:-512}"
shift || true
SHOTS=("$@")
[ ${#SHOTS[@]} -eq 0 ] && SHOTS=(hero pillar ends)
HOST="${CHIMERA_HOST:-chimera}"
BLENDER='"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"'

ssh "$HOST" "if not exist pillars-of-creation\\cad\\battery\\mesh mkdir pillars-of-creation\\cad\\battery\\mesh & if not exist pillars-of-creation\\render\\out mkdir pillars-of-creation\\render\\out"
scp -q cad/battery/mesh/*.stl "$HOST:pillars-of-creation/cad/battery/mesh/"
scp -q render/battery_scene.py "$HOST:pillars-of-creation/render/"

cmd="cd pillars-of-creation"
for s in "${SHOTS[@]}"; do
  cmd+=" && $BLENDER -b -P render\\battery_scene.py -- --shot $s --samples $SAMPLES --gpu --out render\\out\\battery_$s.jpg"
done
ssh "$HOST" "$cmd" 2>&1 | grep -E "\[render\]|Error|Traceback" || true

mkdir -p render/out
for s in "${SHOTS[@]}"; do
  scp -q "$HOST:pillars-of-creation/render/out/battery_$s.jpg" render/out/
  echo "fetched render/out/battery_$s.jpg"
done
