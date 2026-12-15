@echo off
REM A-share close pipeline (run after 15:35): gate -> momentum -> stockbee -> VCP -> global -> breakout plans -> tracker -> kc50 panic watch -> volume regime -> contrarian chain (news failure -> gate) -> theme detector -> episodic pivot -> breadth -> macro regime -> market top detector.
REM Order matters: the gate file feeds every downstream screener; the global signal
REM gates breakout plan actionability (VCP buys only on RISK_ON days).
REM Bar source is pinned to Tencent: Eastmoney rate-limits hard after repeated runs
REM (data_layer also has a 5-consecutive-failure circuit breaker for auto mode).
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

REM ==== edit these two lines to match your account ====
set "ACCOUNT=25000"
set "RISK_PCT=1.0"

set "LOG=logs\ashare_close.log"
echo ==== %date% %time% ==== >> "%LOG%"
%PY% skills\ashare-market-gate\scripts\market_gate.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\screen_momentum.py --refresh-snapshot --bar-source tx --include-uncached --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-stockbee-signals\scripts\screen_stockbee.py --bar-source tx --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-vcp\scripts\screen_vcp.py --bar-source tx --include-uncached --max-candidates 800 --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-global-signal\scripts\global_signal.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-breakout-planner\scripts\plan_breakouts.py --account %ACCOUNT% --risk-pct %RISK_PCT% --max-position-pct 20 --min-grade A --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\track_plans.py --bar-source tx --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\kc50_panic_watch.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\volume_regime_matrix.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-news-reaction-failure\scripts\detect_news_failure.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-contrarian-gate\scripts\build_contrarian_gate.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-theme-detector\scripts\detect_themes.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-episodic-pivot\scripts\screen_episodic_pivots.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-breadth\scripts\breadth_dashboard.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-macro-regime\scripts\detect_macro_regime.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% skills\ashare-market-top-detector\scripts\detect_market_top.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\gap_forecast.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\gapdown_fade_watch.py --mode close --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\low_gap_watch.py --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\dip_next_open_watch.py --mode close --output-dir reports\ >> "%LOG%" 2>&1
%PY% scripts\ashare\momentum_state_watch.py --output-dir reports\ >> "%LOG%" 2>&1

popd
endlocal
