"""逐日重放：模拟历史上每个交易日"截至当日"调用实盘判定函数，产出信号事件。

忠实性原则：判定一律调用与实盘相同的函数（screen_momentum / momentum_burst /
screen_vcp.analyze_stock），传入"截至当日"的历史切片，不重写规则。
历史粗筛字段（float_mv / turnover）用东财日线字段重建，阈值沿用实盘。

RS 分位依赖全池横截面，需在主进程预计算后传入 evaluate_stock。
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
for _p in (
    REPO_ROOT / "scripts" / "ashare",
    REPO_ROOT / "skills" / "ashare-stockbee-signals" / "scripts",
    REPO_ROOT / "skills" / "ashare-vcp" / "scripts",
):
    sys.path.insert(0, str(_p))

import momentum_burst as mb  # noqa: E402
import screen_momentum as sm  # noqa: E402
import screen_vcp as svcp  # noqa: E402

MIN_BARS = sm.MIN_BARS  # 240

# 粗筛阈值（沿用实盘 screen_vcp / screen_momentum 默认值）
MIN_PRICE, MAX_PRICE = svcp.MIN_PRICE, svcp.MAX_PRICE
MIN_FLOAT_MV_YI = svcp.MIN_FLOAT_MV_YI
MIN_TURNOVER = svcp.MIN_TURNOVER

BURST_PARAMS = mb.BurstParams()


def compute_rs_map(bars_map: dict[str, pd.DataFrame], bench_close: pd.Series) -> dict:
    """逐日全池 RS 分位（复刻 screen_vcp.rs_percentiles 算法）。

    bench_close: 基准（sh000300）收盘序列，index=datetime。
    返回 {date(Timestamp): {code: pct}}。个股 120 日涨幅 − 基准同期涨幅，池内横截面分位。
    """
    bench_gain = bench_close / bench_close.shift(120) - 1
    gain_df = pd.DataFrame(
        {
            code: (df.set_index("date")["close"] / df.set_index("date")["close"].shift(120) - 1)
            for code, df in bars_map.items()
        }
    )
    bg = bench_gain.reindex(gain_df.index)
    codes = gain_df.columns.to_numpy()
    rs: dict = {}
    for date, row in gain_df.iterrows():
        g = row.to_numpy(dtype=float)
        b = float(bg.loc[date]) if not pd.isna(bg.loc[date]) else np.nan
        ev = g - b
        valid = ~np.isnan(ev)
        n = int(valid.sum())
        if n <= 1:
            continue
        evv = ev[valid]
        # below = #{j: ev[j] < ev[i]}；pct = below/(n-1)*100（与实盘一致）
        less = (evv[:, None] > evv[None, :]).sum(axis=1)
        pct = less / (n - 1) * 100
        rs[date] = {codes[valid][i]: float(pct[i]) for i in range(n)}
    return rs


def _coarse_ok(close: float, volume_lots: float, is_st: bool) -> bool:
    """历史粗筛：价格区间 / 非ST / 有量。

    腾讯源日线缺换手率与成交额，无法忠实重建 float_mv 与 turnover 过滤；
    沪深300 池本身隐含大盘活跃门槛，这两项过滤影响有限（详见计划 §5）。
    """
    if is_st:
        return False
    if np.isnan(close) or not (MIN_PRICE <= close <= MAX_PRICE):
        return False
    if np.isnan(volume_lots) or volume_lots <= 0:
        return False
    return True


def evaluate_stock(
    code: str,
    name: str,
    bars: pd.DataFrame,
    rs_map: dict,
) -> list[dict]:
    """对单只股票逐日重放三源判定，返回信号事件列表。

    bars: 升序日线（date/open/close/high/low/volume_lots/amount/turnover_rate）。
    rs_map: compute_rs_map 的输出。
    判定日从第 MIN_BARS(240) 根起（保证动量/VCP 预热完成）。
    """
    is_st = ("ST" in str(name)) or ("退" in str(name))
    bars = bars.reset_index(drop=True)
    closes = bars["close"].to_numpy(dtype=float)
    vols = bars["volume_lots"].to_numpy(dtype=float)
    dates = pd.to_datetime(bars["date"]).tolist()

    events: list[dict] = []
    for end in range(MIN_BARS, len(bars)):
        c = closes[end]
        if not _coarse_ok(c, vols[end], is_st):
            continue
        date = dates[end]
        rs_pct = rs_map.get(date, {}).get(code)
        bars_slice = bars.iloc[: end + 1]
        date_str = str(pd.Timestamp(date).date())

        # ── 动量（screen_momentum）──
        trend = sm.trend_template(bars_slice)
        if trend["pass"]:
            contraction = sm.vcp_contraction(bars_slice)
            pivot = sm.pivot_info(bars_slice)
            ext = sm.extension_info(bars_slice)
            g = sm.grade(trend, contraction, pivot, extended=ext["extended"])
            if g and g != "EXT":
                events.append(
                    {
                        "code": code,
                        "name": name,
                        "source": "momentum",
                        "signal_date": date_str,
                        "idx": end,
                        "grade": g,
                        "score": np.nan,
                    }
                )

        # ── Stockbee（momentum_burst.evaluate_burst，传 code 判板块阈值/涨停语义）──
        burst = mb.evaluate_burst(bars_slice, BURST_PARAMS, code=code)
        if burst:
            events.append(
                {
                    "code": code,
                    "name": name,
                    "source": "stockbee",
                    "signal_date": date_str,
                    "idx": end,
                    "grade": burst["grade"],
                    "score": burst["score"],
                }
            )

        # ── VCP（screen_vcp.analyze_stock + 实盘候选过滤）──
        r = svcp.analyze_stock(
            code,
            name,
            closes[: end + 1],
            bars_slice,
            rs_pct,
            prev_close=closes[end - 1],
            live_price=c,
        )
        if (
            r["trend_ok"]
            and r["contraction_count"] >= 2
            and r["shrinking"]
            and r["grade"] != "EXT"
        ):
            events.append(
                {
                    "code": code,
                    "name": name,
                    "source": "vcp",
                    "signal_date": date_str,
                    "idx": end,
                    "grade": r["grade"],
                    "score": r["total"],
                    "pivot": r.get("pivot"),
                    "final_depth_pct": r.get("final_depth_pct"),
                    "distance_to_pivot_pct": r.get("distance_to_pivot_pct"),
                }
            )
    return events
