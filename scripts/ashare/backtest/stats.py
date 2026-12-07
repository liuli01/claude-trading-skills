"""forward 收益、等权基准、超额与显著性统计。

入场 = 信号次日开盘价（T+1 可成交的悲观假设）；持有 T+1/T+5/T+10/T+20 收盘卖出。
基准 = 同日池内所有可交易股票的等权 forward 收益。超额 = 信号收益 − 基准。
"""

from __future__ import annotations

import math
import statistics

import numpy as np
import pandas as pd

HORIZONS = (1, 5, 10, 20)

# 交易成本（往返，含佣金/印花税/过户费；忽略最低 5 元的小额影响）
BUY_FEE = 0.00025 + 0.00001  # 买入佣金 + 过户费
SELL_FEE = 0.00025 + 0.0005 + 0.00001  # 卖出佣金 + 印花税 + 过户费
FRICTION = BUY_FEE + SELL_FEE


def forward_returns_series(bars: pd.DataFrame, entry: str = "next_open") -> pd.DataFrame:
    """对单只股票计算逐日 forward 收益（含成本）。

    entry 决定入场价：
    - "next_open"（默认）：信号日 idx 入场 open[idx+1]（T+1 可成交的悲观假设）。
    - "close"：信号日 idx 收盘入场 close[idx]（存在前视偏差，仅作上限参考）。

    持有 h 天后出场 close[idx+h]（h∈HORIZONS）。
    T+1 = 持有 1 天，T+5 = 5 天，依此类推。
    返回 DataFrame(index=date, columns=[fwd1,fwd5,fwd10,fwd20])，单位 %。
    """
    opens = bars["open"].to_numpy(dtype=float)
    closes = bars["close"].to_numpy(dtype=float)
    dates = pd.to_datetime(bars["date"])
    n = len(bars)
    if entry == "close":
        e_idx = np.arange(0, n)  # 信号日 idx 收盘入场
        entry_price = closes
    elif entry == "next_open":
        e_idx = np.arange(1, n)  # 入场索引（信号日 idx 从 0 到 n-2）
        entry_price = opens
    else:
        raise ValueError(f"未知 entry: {entry!r}")
    data: dict = {}
    for h in HORIZONS:
        rets = np.full(n, np.nan)
        if entry == "next_open":
            # 入场 open[idx+1]，持有 h 天出场 close[idx+h]（T+1 = close[idx+1]/open[idx+1]）
            x_idx = e_idx + (h - 1)
        else:
            # 信号日收盘入场 close[idx]，持有 h 天出场 close[idx+h]
            x_idx = e_idx + h
        valid = x_idx < n
        entry_ = entry_price[e_idx[valid]]
        exit_ = closes[x_idx[valid]]
        sig_idx = e_idx[valid]
        if entry == "next_open":
            sig_idx = sig_idx - 1  # 入场索引对应信号日 idx = e_idx - 1
        rets[sig_idx] = (exit_ / entry_ - 1) * 100 - FRICTION * 100
        data[f"fwd{h}"] = rets
    return pd.DataFrame(data, index=dates)


def compute_benchmark(all_fwd: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """等权基准：每日池内所有股票 forward 收益的等权平均。

    all_fwd: {code: forward_returns_series 输出}。返回 DataFrame(index=date, columns=[fwd...])。
    """
    cols: dict = {}
    for h in HORIZONS:
        frame = pd.DataFrame({code: df[f"fwd{h}"] for code, df in all_fwd.items()})
        cols[f"fwd{h}"] = frame.mean(axis=1, skipna=True)
    return pd.DataFrame(cols)


def attach_returns(
    events: list[dict], all_fwd: dict[str, pd.DataFrame], bench: pd.DataFrame
) -> list[dict]:
    """给每个事件附上 forward 收益与超额（相对等权基准）。"""
    for ev in events:
        code = ev["code"]
        date = pd.Timestamp(ev["signal_date"])
        df = all_fwd.get(code)
        if df is None or date not in df.index:
            for h in HORIZONS:
                ev[f"fwd{h}"] = np.nan
                ev[f"excess{h}"] = np.nan
            continue
        b = bench.loc[date] if date in bench.index else None
        for h in HORIZONS:
            ret = df.loc[date, f"fwd{h}"]
            ev[f"fwd{h}"] = float(ret) if not pd.isna(ret) else np.nan
            bval = float(b[f"fwd{h}"]) if (b is not None and not pd.isna(b[f"fwd{h}"])) else np.nan
            ev[f"excess{h}"] = (
                ev[f"fwd{h}"] - bval
                if (not np.isnan(ev[f"fwd{h}"]) and not np.isnan(bval))
                else np.nan
            )
    return events


def t_test(vals: list[float]) -> tuple[float | None, float | None]:
    """单样本 t 检验（mean>0）。返回 (t, p)，p 用正态近似（大样本）。"""
    vals = [v for v in vals if v is not None and not (isinstance(v, float) and math.isnan(v))]
    n = len(vals)
    if n < 2:
        return None, None
    mean = statistics.mean(vals)
    sd = statistics.stdev(vals)
    if sd == 0:
        return None, None
    t = mean / (sd / math.sqrt(n))
    p = 2 * (1 - 0.5 * (1 + math.erf(abs(t) / math.sqrt(2))))
    return t, p


def _stats_block(vals: list[float]) -> dict:
    vals = [v for v in vals if not (isinstance(v, float) and math.isnan(v))]
    if not vals:
        return {"n": 0, "mean": None, "median": None, "win_rate": None}
    arr = np.asarray(vals, dtype=float)
    return {
        "n": len(vals),
        "mean": round(float(arr.mean()), 2),
        "median": round(float(np.median(arr)), 2),
        "win_rate": round(float((arr > 0).mean()) * 100, 1),
    }


def summarize(events: list[dict], sources=("momentum", "stockbee", "vcp")) -> dict:
    """按 source×horizon 聚合收益/超额/显著性。"""
    out: dict = {}
    for source in sources:
        evs = [e for e in events if e["source"] == source]
        block: dict = {"total_signals": len(evs)}
        for h in HORIZONS:
            rets = [e[f"fwd{h}"] for e in evs]
            exc = [e[f"excess{h}"] for e in evs]
            rs = _stats_block(rets)
            es = _stats_block(exc)
            t, p = t_test(exc)
            block[f"h{h}"] = {
                **rs,
                "mean_excess": es["mean"],
                "median_excess": es["median"],
                "excess_win_rate": es["win_rate"],
                "t_excess": round(t, 2) if t is not None else None,
                "p_excess": round(p, 4) if p is not None else None,
            }
        out[source] = block
    return out


def stratify(events: list[dict], by: str, sources=("momentum", "stockbee", "vcp")) -> dict:
    """按字段分层（grade 或 year）统计 T+20 收益。"""
    out: dict = {}
    for source in sources:
        evs = [e for e in events if e["source"] == source]
        groups: dict = {}
        for e in evs:
            if by == "grade":
                key = e.get("grade") or "?"
            elif by == "year":
                key = str(pd.Timestamp(e["signal_date"]).year)
            else:
                key = str(e.get(by))
            groups.setdefault(key, []).append(e)
        strat: dict = {}
        for key, gs in sorted(groups.items()):
            rets = [g[f"fwd20"] for g in gs]
            exc = [g[f"excess20"] for g in gs]
            rs = _stats_block(rets)
            es = _stats_block(exc)
            strat[key] = {**rs, "mean_excess": es["mean"], "excess_win_rate": es["win_rate"]}
        out[source] = strat
    return out
