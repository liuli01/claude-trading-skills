"""闸门合成：单指数评估（派发日 + FTD + MA50 + 承压）与三指数总闸门构建。"""

from __future__ import annotations

import distribution_day_tracker as ddt
import ftd_tracker as ft
import pandas as pd
import risk_classifier as rc
from models import GateResult, IndexConfig, IndexResult

MA_WINDOW = 50
MA20_WINDOW = 20
DD_PRESSURE_COUNT = 5  # 确认上升趋势中，活跃派发日达到该数即视为承压
OVERBOUGHT_TH = 8.0  # 乖离MA20 ≥+8% → 超买（图谱验证：超买继续涨，非卖出信号）
OVERSOLD_TH = -8.0  # 乖离MA20 ≤-8% → 极端超卖（弱反弹）
UP_STREAK_NOTE_TH = 5  # 连涨≥5日 → 动量确认备注（图谱：+3.22%/77%/t=4.96）


def _compute_momentum(bars: pd.DataFrame) -> dict:
    """计算动量指标：连涨/连跌天数 + 乖离MA20（图谱验证过的动量市场信号）。"""
    closes = bars["close"].astype(float)
    n = len(closes)
    up_streak = down_streak = 0
    if n >= 2:
        rets = closes.diff()
        # 从最后一根往前数连续同向
        last_dir = 0  # 1=涨, -1=跌, 0=平
        for i in range(n - 1, 0, -1):
            d = rets.iloc[i]
            cur_dir = 1 if d > 0 else (-1 if d < 0 else 0)
            if cur_dir == 0:
                break
            if last_dir == 0:
                last_dir = cur_dir
            elif cur_dir != last_dir:
                break
            if cur_dir == 1:
                up_streak += 1
            else:
                down_streak += 1
    deviation = None
    if n >= MA20_WINDOW:
        ma20 = float(closes.rolling(MA20_WINDOW).mean().iloc[-1])
        deviation = round((closes.iloc[-1] / ma20 - 1) * 100, 2)
    return {"up_streak": up_streak, "down_streak": down_streak, "deviation_pct": deviation}


def _compute_amp_ratio(bars: pd.DataFrame, lookback: int = 5) -> float | None:
    """当日振幅 / 前 lookback 日振幅均值（波动率聚集效应，图谱 t=21~28）。

    振幅 = (high - low) / 前收。None = 数据不足。
    """
    if len(bars) < lookback + 2 or "high" not in bars.columns or "low" not in bars.columns:
        return None
    high = bars["high"].astype(float)
    low = bars["low"].astype(float)
    prev_close = bars["close"].astype(float).shift(1)
    amp = (high - low) / prev_close * 100
    amp_ma = amp.shift(1).rolling(lookback).mean()
    today_amp = amp.iloc[-1]
    today_ma = amp_ma.iloc[-1]
    if pd.isna(today_amp) or pd.isna(today_ma) or today_ma == 0:
        return None
    return round(float(today_amp / today_ma), 2)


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
    momentum = _compute_momentum(bars)
    amp_ratio = _compute_amp_ratio(bars)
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
        momentum=momentum,
        amp_ratio=amp_ratio,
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
        # 动量指标备注（图谱验证：A股是动量市场）
        m = r.momentum
        if m["up_streak"] >= UP_STREAK_NOTE_TH:
            notes.append(
                f"📈 {r.name} 连涨{m['up_streak']}日（动量确认，图谱：连涨≥5日后5日+3.22%/77%）"
            )
        dev = m["deviation_pct"]
        if dev is not None and dev >= OVERBOUGHT_TH:
            notes.append(
                f"🔥 {r.name} 乖离MA20 {dev}%（超买；图谱：超买继续涨，非卖出信号）"
            )
        elif dev is not None and dev <= OVERSOLD_TH:
            notes.append(
                f"❄️ {r.name} 乖离MA20 {dev}%（极端超卖；图谱：弱反弹，观察级）"
            )
    if not notes:
        notes.append("无 FTD 信号；闸门等级由派发日计数驱动")
    return GateResult(
        date=date,
        level=level,
        position_cap_pct=rc.position_cap(level),
        index_results=results,
        notes=notes,
    )
