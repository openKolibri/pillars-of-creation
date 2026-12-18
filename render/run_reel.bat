@echo off
setlocal enabledelayedexpansion
rem Unattended 10 s Stories reel on Chimera: frames (resumable), then the titled MP4.
rem Started detached by render/chimera_film.sh reel-start.
cd /d %USERPROFILE%\pillars-of-creation
set BL="C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
set OUT=render\out\reel
if not exist %OUT% mkdir %OUT%
del /q %OUT%\DONE.txt 2>nul
echo !date! !time! start >> %OUT%\run.log
for /l %%i in (1,1,3) do (
  %BL% -b -P render\reel.py -- --gpu --samples %1 --out %OUT% >> %OUT%\blender.log 2>&1
  echo !date! !time! render pass %%i exit !errorlevel! >> %OUT%\run.log
)
%BL% -b -P render\reel.py -- --encode --out %OUT% >> %OUT%\blender.log 2>&1
echo !date! !time! encode exit !errorlevel! >> %OUT%\run.log
%BL% -b -P render\reel.py -- --encode --out %OUT% --still 10 --still 50 --still 100 --still 150 --still 185 --still 230 --still 290 >> %OUT%\blender.log 2>&1
if exist %OUT%\pillars_reel_story.mp4 echo !date! !time! done > %OUT%\DONE.txt
