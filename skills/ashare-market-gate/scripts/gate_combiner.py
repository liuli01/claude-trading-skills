"""闸门合成：单指数评估（派发日 + FTD + MA50 + 承压）与三指数总闸门构建。"""

from __future__ import annotations

import distribution_day_tracker as ddt
import ftd_tracker as ft
import pandas as pd
import risk_classifier as rc
from models import GateResult, IndexConfig, IndexResult

MA_WINDOW = 50
DD_PRESSURE_COUNT = 5  # 确认上升趋势中，活跃派发日达到该数即视为承压


def evaluate_index(cfg: IndexConfig, bars: pd.DataFrame) -> IndexResult:
    """评估单指数：派发日计数、MA50 位置、FTD 状态、风险等级。"""
    base = dict(
        symbol=cfg.symbol,
        name=cfg.name,
        latest_date="",
        close=0.0,
        d5=0,
        d15=0,
        d25=0,
        below_ma50=None,
        risk_level="NORMAL",
        ftd_state="NO_SIGNAL",
        ftd_detail={"role": cfg.role},
    )
    if bars.empty or len(bars) < 2:
        return IndexResult(**base, data_error="指数日线数据缺失或不足")

    latest = bars.iloc[-1]
    close = float(latest["close"])
    dds = ddt.detect_distribution_days(bars)
    counts = ddt.window_counts(dds, total_sessions=len(bars))

    below_ma50: bool | None = None
    if len(bars) >= MA_WINDOW:
        ma50 = float(bars["close"].rolling(MA_WINDOW).mean().iloc[-1])
        below_ma50 = bool(close < ma50)

    ftd = ft.track_ftd(bars, cfg.ftd_gain_pct)
    under_pressure = False
    if ftd["state"] in ("FTD_CONFIRMED", "UPTREND_RESUMED"):
        below_ftd_low = ftd["ftd_low"] is not None and close < ftd["ftd_low"]
        under_pressure = bool(
            counts["d25"] >= DD_PRESSURE_COUNT or below_ma50 is True or below_ftd_low
        )

    risk = rc.classify_risk(counts["d5"], counts["d15"], counts["d25"], below_ma50)
    return IndexResult(
        symbol=cfg.symbol,
        name=cfg.name,
        latest_date=str(latest["date"]),
        close=close,
        d5=counts["d5"],
        d15=counts["d15"],
        d25=counts["d25"],
        below_ma50=below_ma50,
        risk_level=risk,
        ftd_state=ftd["state"],
        ftd_detail={
            **ftd,
            "role": cfg.role,
            "under_pressure": under_pressure,
            "ftd_gain_pct": cfg.ftd_gain_pct,
        },
        dd_records=[r for r in dds if r.status == "active"],
    )


def build_gate(results: list[IndexResult], date: str) -> GateResult:
    """三指数合成总闸门：等级 + 新仓上限 + 备注。"""
    level = rc.combine_gate_level(results)
    notes: list[str] = []
    for r in results:
        if r.data_error:
            notes.append(f"⚠️ {r.name} 数据不完整（{r.data_error}），该指数未参与评级")
        if r.ftd_state == "FTD_CONFIRMED":
            notes.append(
                f"✅ {r.name} FTD 跟进日确认于 {r.ftd_detail.get('ftd_date')}，上升趋势进行中"
            )
        elif r.ftd_state == "UPTREND_RESUMED":
            notes.append(f"✅ {r.name} 创新高，上升趋势恢复（未经 FTD）")
        elif r.ftd_state == "FTD_WINDOW":
            notes.append(
                f"👀 {r.name} 处于 FTD 窗口（第 {r.ftd_detail.get('rally_day')} 天），留意放量大涨日"
            )
        if r.ftd_detail.get("under_pressure"):
            notes.append(f"⚠️ {r.name} 上升趋势承压（派发日密集/跌破MA50或FTD日低点）")
    if not notes:
        notes.append("无 FTD 信号；闸门等级由派发日计数驱动")
    return GateResult(
        date=date,
        level=level,
        position_cap_pct=rc.position_cap(level),
        index_results=results,
        notes=notes,
    )
