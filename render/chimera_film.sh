#!/usr/bin/env bash
# Render the design-review film (render/film.py) on Chimera, detached: it keeps running with this Mac off.
#
#   render/chimera_film.sh probe          # ship, then time one frame per section at full settings
#   render/chimera_film.sh start [128]     # ship, then launch frames + encode in the background (samples, default 128)
#   render/chimera_film.sh status         # tail of the progress log (frame, ETA)
#   render/chimera_film.sh fetch          # copy the MP4 back to render/out/film/
#   render/chimera_film.sh reel-start      # the 10 s vertical Stories reel (render/reel.py), same way
#   render/chimera_film.sh reel-status     # its progress
#   render/chimera_film.sh reel-fetch      # MP4 + check stills back to render/out/reel/
set -euo pipefail
cd "$(dirname "$0")/.."
HOST="${CHIMERA_HOST:-chimera}"
BLENDER='"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"'

ship() {   # scripts every time; meshes (~40 MB) only with MESHES=1 or on the first run
  ssh "$HOST" "if not exist pillars-of-creation\\render\\out\\film mkdir pillars-of-creation\\render\\out\\film"
  local files=(render/*.py render/run_*.bat hardware/flex-led/layouts/*.json)
  [ "${MESHES:-0}" = 1 ] && files+=(cad/*/mesh cad/*/bodies.json)
  COPYFILE_DISABLE=1 tar czf - --exclude='*.sc' --exclude='*.step' "${files[@]}" | ssh "$HOST" "cd pillars-of-creation && tar xzf -"
}

case "${1:-status}" in
  probe)
    ship
    ssh "$HOST" "cd pillars-of-creation && $BLENDER -b -P render\\film.py -- --gpu --probe --samples ${2:-128} --out render\\out\\film_probe" \
      | grep -E "\[film\]|Error|Traceback" ;;
  start)
    ship
    # Win32_Process.Create: the job belongs to WMI, not to this ssh session, so it survives the disconnect.
    ssh "$HOST" "powershell -NoProfile -Command \"\$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine='cmd /c %USERPROFILE%\\pillars-of-creation\\render\\run_film.bat ${2:-128}'; CurrentDirectory=\$env:USERPROFILE + '\\pillars-of-creation'}; 'pid ' + \$r.ProcessId + ' rc ' + \$r.ReturnValue\"" ;;
  status)
    ssh "$HOST" "powershell -NoProfile -Command \"Get-Content \$env:USERPROFILE\\pillars-of-creation\\render\\out\\film\\progress.log -Tail 5; Get-Content \$env:USERPROFILE\\pillars-of-creation\\render\\out\\film\\run.log -ErrorAction SilentlyContinue\"" ;;
  fetch)
    mkdir -p render/out/film
    scp "$HOST:pillars-of-creation/render/out/film/pillars_design_review.mp4" render/out/film/ ;;
  reel-start)
    ship
    ssh "$HOST" "powershell -NoProfile -Command \"\$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine='cmd /c %USERPROFILE%\\pillars-of-creation\\render\\run_reel.bat ${2:-128}'; CurrentDirectory=\$env:USERPROFILE + '\\pillars-of-creation'}; 'pid ' + \$r.ProcessId + ' rc ' + \$r.ReturnValue\"" ;;
  reel-status)
    ssh "$HOST" "powershell -NoProfile -Command \"Get-Content \$env:USERPROFILE\\pillars-of-creation\\render\\out\\reel\\progress.log -Tail 3 -ErrorAction SilentlyContinue; Get-Content \$env:USERPROFILE\\pillars-of-creation\\render\\out\\reel\\run.log -ErrorAction SilentlyContinue\"" ;;
  reel-fetch)
    mkdir -p render/out/reel
    scp "$HOST:pillars-of-creation/render/out/reel/pillars_reel_story.mp4" "$HOST:pillars-of-creation/render/out/reel/still_*.jpg" render/out/reel/ ;;
esac
