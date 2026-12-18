@echo off
setlocal enabledelayedexpansion
rem Unattended film render on Chimera: frames (resumable; retried if Blender dies), then the captioned MP4.
rem Started detached by render/chimera_film.sh; safe to re-run, finished frames are skipped.
cd /d %USERPROFILE%\pillars-of-creation
set BL="C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
set OUT=render\out\film
if not exist %OUT% mkdir %OUT%
del /q %OUT%\DONE.txt 2>nul
echo !date! !time! start >> %OUT%\run.log
for /l %%i in (1,1,4) do (
  %BL% -b -P render\film.py -- --gpu --samples %1 --out %OUT% >> %OUT%\blender.log 2>&1
  echo !date! !time! render pass %%i exit !errorlevel! >> %OUT%\run.log
)
%BL% -b -P render\film.py -- --encode --out %OUT% >> %OUT%\blender.log 2>&1
echo !date! !time! encode exit !errorlevel! >> %OUT%\run.log
if exist %OUT%\pillars_design_review.mp4 echo !date! !time! done > %OUT%\DONE.txt
