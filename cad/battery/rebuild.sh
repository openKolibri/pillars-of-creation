#!/usr/bin/env bash
# Rebuild the HCC cell at new dimensions and re-export STEP + per-body STL meshes for Blender.
#   cad/battery/rebuild.sh D=6.5 L=40 P=2.5
# Any parameter of hcc_cell.sc can be set: D, L, lip, recess, seal_h, P, dl, lead_len.
set -euo pipefail
cd "$(dirname "$0")"
CLI="${SOLIDCRAFT_CLI:-/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli}"
args=()
for kv in "$@"; do args+=(--param "$kv"); done
"$CLI" run export_meshes.json --in hcc_cell.sc --script-relative "${args[@]+"${args[@]}"}" \
  --out hcc_cell.step --save hcc_cell.sc --results | tail -n 40
