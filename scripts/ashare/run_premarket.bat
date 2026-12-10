@echo off
REM A-share premarket snapshot: refresh market gate, news feed, then quote the watchlist.
REM Scheduled weekly on trading weekdays at 09:20 (see register_tasks.bat).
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

set "LOG=logs\ashare_premarket.log"
echo ==== %date% %time% ==== >> "%LOG%"
%PY% skills\ashare-market-gate\scripts\market_gate.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\news_feed.py --hours 24 --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-global-signal\scripts\global_signal.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\watch_positions.py >> "%LOG%" 2>&1

popd
endlocal
