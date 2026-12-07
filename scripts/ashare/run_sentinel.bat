@echo off
REM A-share watchlist sentinel: one shot per run, prints ALERT only on state change.
REM Registered to repeat every 2 minutes during 09:25-15:05 on weekdays.
REM The script itself idles outside trading hours and on weekends.
setlocal
chcp 65001 >nul
set "ROOT=%~dp0..\.."
pushd "%ROOT%" >nul || exit /b 1
if not exist "logs" mkdir "logs"

set "PY=py -3"
%PY% -V >nul 2>&1 || set "PY=python"
%PY% -V >nul 2>&1 || set "PY=python3"
%PY% -V >nul 2>&1 || (
    echo [ERROR] Python 3 not found in PATH 1>&2
    popd
    exit /b 1
)

set "LOG=logs\ashare_sentinel.log"
echo ==== %date% %time% ==== >> "%LOG%"
%PY% scripts\ashare\watch_positions.py >> "%LOG%" 2>&1

popd
endlocal
