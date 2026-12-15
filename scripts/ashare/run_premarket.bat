@echo off
REM A-share premarket snapshot: market gate, news feed, global signal, open-auction sell advice,
REM then quote the watchlist. Runs AFTER the 09:25 call auction so the advice has real open prices.
REM Scheduled weekly on trading weekdays at 09:26 (see register_tasks.bat).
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
%PY% scripts\ashare\open_auction_advice.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\close_forecast.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\gapdown_fade_watch.py --mode preview --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\dip_next_open_watch.py --mode preview --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\watch_positions.py >> "%LOG%" 2>&1

popd
endlocal
