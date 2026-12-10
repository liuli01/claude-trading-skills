@echo off
REM Register the three A-share scheduled tasks with Windows Task Scheduler.
REM Run this file once (double-click is fine; use an elevated prompt if access is denied).
REM
REM To remove them later:
REM   schtasks /Delete /TN "A-share Premarket" /F
REM   schtasks /Delete /TN "A-share Sentinel" /F
REM   schtasks /Delete /TN "A-share Close Pipeline" /F
setlocal
set "HERE=%~dp0"

if not exist "%HERE%run_premarket.bat" (
    echo [ERROR] run_premarket.bat not found next to this file 1>&2
    exit /b 1
)

REM Premarket at 09:26 (not 09:20): the open-auction sell advice needs the
REM 09:25 call-auction match price to compute the opening gap.
schtasks /Create /TN "A-share Premarket" /F ^
    /TR "\"%HERE%run_premarket.bat\"" ^
    /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 09:26

schtasks /Create /TN "A-share Sentinel" /F ^
    /TR "\"%HERE%run_sentinel.bat\"" ^
    /SC MINUTE /MO 2 /ST 09:25 /ET 15:05

REM Close pipeline at 15:35 (not 15:10): index daily bars (Tencent/EM) are only
REM published ~15:30+; running at 15:10 makes the gate read yesterday's close
REM and miss a same-day FTD (observed 2026-12-08).
schtasks /Create /TN "A-share Close Pipeline" /F ^
    /TR "\"%HERE%run_close.bat\"" ^
    /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 15:35

echo.
echo Registered tasks:
schtasks /Query /TN "A-share Premarket" /FO LIST | findstr /C:"TaskName" /C:"Next Run Time"
schtasks /Query /TN "A-share Sentinel" /FO LIST | findstr /C:"TaskName" /C:"Next Run Time"
schtasks /Query /TN "A-share Close Pipeline" /FO LIST | findstr /C:"TaskName" /C:"Next Run Time"
endlocal
