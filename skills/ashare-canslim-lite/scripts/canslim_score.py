"""CANSLIM-lite 纯评分（移植自美股 canslim-screener 的六维思路）。

C 当季盈利 / A 年度盈利 / N 新高 / S 供需 / L 龙头 / M 大盘。
I（机构）在 A 股无稳定免费数据，不计分，报告中标注。
"""

from __future__ import annotations

import math

import pandas as pd

RS_LOOKBACK = 120
GRADE_THRESHOLDS = (("A", 70), ("B", 55), ("C", 40))


def _num(v) -> float | None:
    """NaN/None → None。"""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def score_c(profit_yoy: float | None) -> int:
    """当季净利润同比。"""
    v = _num(profit_yoy)
    if v is None:
        return 0
    if v >= 25:
        return 20
    if v >= 15:
        return 12
    if v >= 0:
        return 5
    return 0


def score_a(annual_yoy: float | None) -> int:
    """上年年报净利润同比。"""
    return score_c(annual_yoy)


def score_n(distance_from_high_pct: float | None) -> int:
    """距 52 周高百分比。"""
    v = _num(distance_from_high_pct)
    if v is None:
        return 0
    if v <= 5:
        return 15
    if v <= 15:
        return 10
    if v <= 25:
        return 5
    return 0


def score_s(turnover_rate: float | None) -> int:
    """换手率（%）：过热或过冷都降分。"""
    v = _num(turnover_rate)
    if v is None:
        return 3
    if 2.0 <= v <= 10.0:
        return 15
    if 1.0 <= v < 2.0 or 10.0 < v <= 15.0:
        return 8
    return 3


def score_l(rs_percentile: float | None) -> int:
    v = _num(rs_percentile)
    if v is None:
        return 0
    if v >= 80:
        return 15
    if v >= 60:
        return 10
    if v >= 40:
        return 5
    return 0


def score_m(gate_level: str | None) -> int:
    """M 对接市场闸门。无闸门信息不惩罚（报告中标注）。"""
    if gate_level == "CAUTION":
        return 8
    if gate_level in ("HIGH", "SEVERE"):
        return 0
    return 15


def grade(total: int, m_score: int) -> str:
    """按总分定级；M=0（HIGH/SEVERE）强制降一档。"""
    letter = "D"
    for name, threshold in GRADE_THRESHOLDS:
        if total >= threshold:
            letter = name
            break
    if m_score == 0 and letter != "D":
        idx = [n for n, _ in GRADE_THRESHOLDS].index(letter)
        letter = GRADE_THRESHOLDS[min(idx + 1, len(GRADE_THRESHOLDS) - 1)][0]
    return letter


def period_gain(bars: pd.DataFrame, lookback: int = RS_LOOKBACK) -> float | None:
    """最近 lookback 个交易日的收盘涨幅（小数）。"""
    if bars is None or len(bars) < 2:
        return None
    closes = pd.to_numeric(bars["close"], errors="coerce").dropna().tail(lookback + 1)
    if len(closes) < 2 or closes.iloc[0] <= 0:
        return None
    return float(closes.iloc[-1] / closes.iloc[0] - 1)


def rs_percentiles(gains: dict[str, float], benchmark_gain: float) -> dict[str, float]:
    """相对强度分位：个股涨幅 − 基准涨幅，池内百分位（0-100）。"""
    excess = {code: g - benchmark_gain for code, g in gains.items()}
    ordered = sorted(excess.values())
    n = len(ordered)
    out: dict[str, float] = {}
    for code, e in excess.items():
        below = sum(1 for x in ordered if x < e)
        out[code] = round(below / (n - 1) * 100, 1) if n > 1 else 50.0
    return out


# (月, 日, 披露滞后天数)：年报 04-30、Q1 04-30、Q2 08-31、Q3 10-31
_REPORT_PERIODS = ((12, 31, 120), (9, 30, 31), (6, 30, 62), (3, 31, 30))


def latest_report_date(today: str) -> str:
    """最近一个已过披露截止日的报告期（YYYYMMDD）。"""
    d = pd.Timestamp(today)
    for month, day, lag in _REPORT_PERIODS:
        cand = pd.Timestamp(year=d.year, month=month, day=day)
        if cand + pd.Timedelta(days=lag) <= d:
            return cand.strftime("%Y%m%d")
    return pd.Timestamp(year=d.year - 1, month=9, day=30).strftime("%Y%m%d")


def prior_annual_date(report_date: str) -> str:
    """当期报告对应的上一年年报（A 维度）。"""
    year = int(report_date[:4])
    return f"{year - 1}1231"


def parse_fundamentals(df: pd.DataFrame) -> dict[str, dict]:
    """ak.stock_yjbb_em 输出 → {code: 字段dict}。"""
    if df is None or df.empty:
        return {}
    out: dict[str, dict] = {}
    for _, row in df.iterrows():
        code = str(row.get("股票代码", "")).strip()
        if not code:
            continue
        out[code] = {
            "name": str(row.get("股票简称", "")),
            "eps": _num(row.get("每股收益")),
            "profit_yoy": _num(row.get("净利润-同比增长")),
            "revenue_yoy": _num(row.get("营业总收入-同比增长")),
            "roe": _num(row.get("净资产收益率")),
            "gross_margin": _num(row.get("销售毛利率")),
            "industry": str(row.get("所处行业", "") or ""),
        }
    return out


def score_stock(
    fund: dict,
    annual: dict,
    snapshot_row: dict,
    rs_percentile: float | None,
    gate_level: str | None,
) -> dict:
    """综合评分，返回含各维度分与总分/等级的 dict。"""
    price = _num(snapshot_row.get("price"))
    high = _num(snapshot_row.get("high_52w"))
    dist = None
    if price and high and high > 0:
        dist = round((high - price) / high * 100, 2)
    s_c = score_c(fund.get("profit_yoy"))
    s_a = score_a(annual.get("profit_yoy"))
    s_n = score_n(dist)
    s_s = score_s(_num(snapshot_row.get("turnover_rate")))
    s_l = score_l(rs_percentile)
    s_m = score_m(gate_level) if gate_level else 15
    total = s_c + s_a + s_n + s_s + s_l + s_m
    return {
        "scores": {"C": s_c, "A": s_a, "N": s_n, "S": s_s, "L": s_l, "M": s_m},
        "total": total,
        "grade": grade(total, s_m),
        "distance_from_high_pct": dist,
        "rs_percentile": rs_percentile,
    }
