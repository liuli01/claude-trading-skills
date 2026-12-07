"""选股过滤器：延伸度（EXTENDED）与除权价差校正。"""

from __future__ import annotations

from datetime import datetime

EXTENSION_MAX_RET_10D_PCT = 35.0
EXTENSION_MAX_RET_20D_PCT = 50.0
EXTENSION_MAX_DIST_MA20_PCT = 25.0
EXTENSION_MAX_DIST_MA50_PCT = 50.0
EX_RIGHTS_EPS = 0.005


def extension_from_closes(closes) -> dict:
    """延伸度：短线暴涨或远离均线任一超限即 EXTENDED（情绪末段，不设买点）。

    单看 20 日涨幅会漏掉"先横盘、最后 10 天垂直拉升"的形态（宁波东力
    2026-12-02：20 日 +46%、距 MA20 +23%，但 10 日 +39%、距 MA50 +52%）。
    """
    values = [float(x) for x in closes]
    if len(values) < 21:
        return {
            "ret_10d_pct": None,
            "ret_20d_pct": None,
            "dist_ma20_pct": None,
            "dist_ma50_pct": None,
            "extended": False,
        }
    last = values[-1]
    ma20 = sum(values[-20:]) / 20
    ma50 = sum(values[-50:]) / 50 if len(values) >= 50 else None
    ret10 = (last / values[-11] - 1) * 100 if len(values) >= 11 else None
    ret20 = (last / values[-21] - 1) * 100
    dist_ma20 = (last / ma20 - 1) * 100 if ma20 else None
    dist_ma50 = (last / ma50 - 1) * 100 if ma50 else None
    extended = bool(
        (ret10 is not None and ret10 > EXTENSION_MAX_RET_10D_PCT)
        or ret20 > EXTENSION_MAX_RET_20D_PCT
        or (dist_ma20 is not None and dist_ma20 > EXTENSION_MAX_DIST_MA20_PCT)
        or (dist_ma50 is not None and dist_ma50 > EXTENSION_MAX_DIST_MA50_PCT)
    )
    return {
        "ret_10d_pct": round(ret10, 2) if ret10 is not None else None,
        "ret_20d_pct": round(ret20, 2),
        "dist_ma20_pct": round(dist_ma20, 2) if dist_ma20 is not None else None,
        "dist_ma50_pct": round(dist_ma50, 2) if dist_ma50 is not None else None,
        "extended": extended,
    }


def reference_close(dates, closes, today: str | None = None) -> float | None:
    """缓存里"昨收"对应的收盘价。

    收盘后缓存最后一根已经是今天，此时昨收应取倒数第二根；否则会把今天的涨跌幅
    误当成复权因子（2026-12-03 收盘报告曾因此给大量个股打上假"除权调整"）。
    """
    values = [float(x) for x in closes]
    if not values:
        return None
    today = today or datetime.now().strftime("%Y-%m-%d")
    last_str = str(dates[-1])[:10]
    if last_str == today and len(values) >= 2:
        return values[-2]
    return values[-1]


def adjust_pivot(pivot: float, last_close: float, prev_close: float | None) -> tuple[float, float]:
    """除权日把 pivot 从旧复权口径换算到最新口径。

    缓存日线是前复权；若今天除权除息，行情快照的昨收（新口径）与缓存最后收盘
    （旧口径）会不一致，比例即复权因子。差异小于 0.5% 视为四舍五入噪声。
    """
    if not pivot or not last_close or not prev_close or last_close <= 0 or prev_close <= 0:
        return pivot, 1.0
    factor = float(prev_close) / float(last_close)
    if abs(factor - 1) < EX_RIGHTS_EPS:
        return pivot, 1.0
    return round(pivot * factor, 2), factor
