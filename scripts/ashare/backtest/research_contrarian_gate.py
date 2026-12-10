"""逆向闸门回测：利好不涨事件 → 价格确认 READY → 后续收益。

数据：
- 业绩报表按季批量（ak.stock_yjbb_em），2023Q1~2026Q3 共 15 期
- 个股日线：f:/tmp/multiyear（431 只，2022-06~2026-12）
- 基准：沪深300（腾讯源）

事件与评分严格按 skills/ashare-news-reaction-failure/scripts/failure_math.py：
净利同比≥30%、前60日涨幅≥20% 为拥挤、事件日超额≤0 为失败；
评分 拥挤40/反应40/阴线20，A≥70 B≥55。

闸门按 skills/ashare-contrarian-gate/scripts/gate_math.py：
READY = 事件后20个交易日内首次出现 close<MA20 且 MA20 下行；
REJECT = 事件后创新高。统计 READY 之后 20/40 日收益。
"""

import time
from pathlib import Path

import akshare as ak
import numpy as np
import pandas as pd

YJ_DIR = Path("f:/tmp/yjbb")
YJ_DIR.mkdir(parents=True, exist_ok=True)
BARS = Path("f:/tmp/multiyear")

QUARTERS = [f"{y}{q}" for y in (2023, 2024, 2025, 2026) for q in ("0331", "0630", "0930", "1231")]
QUARTERS = [q for q in QUARTERS if q <= "20260930"]

for q in QUARTERS:
    p = YJ_DIR / f"{q}.csv"
    if p.exists() and p.stat().st_size > 1000:
        continue
    try:
        df = ak.stock_yjbb_em(date=q)
        df.to_csv(p, index=False, encoding="utf-8-sig")
        print(f"yjbb {q}: {len(df)} rows", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"yjbb {q} FAIL: {str(exc)[:60]}", flush=True)
    time.sleep(0.5)

# 基准
b = ak.stock_zh_index_daily_tx(symbol="sh000300")
b["date"] = pd.to_datetime(b["date"])
bench_gain = b.set_index("date")["close"].pct_change() * 100

# 业绩事件
ev_rows = []
for q in QUARTERS:
    p = YJ_DIR / f"{q}.csv"
    if not p.exists():
        continue
    df = pd.read_csv(p, dtype={"股票代码": str})
    df = df[df["净利润-同比增长"].notna() & (df["净利润-同比增长"] >= 30)]
    for _, r in df.iterrows():
        code = str(r["股票代码"]).zfill(6)
        ev_rows.append({"code": code, "ann": pd.to_datetime(r["最新公告日期"], errors="coerce"),
                        "yoy": float(r["净利润-同比增长"])})
ev = pd.DataFrame(ev_rows).dropna(subset=["ann"]).drop_duplicates(subset=["code", "ann"])
print(f"净利同比>=30% 的公告记录: {len(ev)}")

events = []
for p in BARS.glob("*.csv"):
    code = p.stem
    sub = ev[ev.code == code]
    if sub.empty:
        continue
    df = pd.read_csv(p, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    n = len(df)
    if n < 150:
        continue
    c, o, h = df["close"], df["open"], df["high"]
    ma20 = c.rolling(20).mean()
    dates = df["date"]
    for _, r in sub.iterrows():
        pos = np.where(dates > r["ann"])[0]
        if len(pos) == 0:
            continue
        t = int(pos[0])
        if t < 61 or t + 21 >= n:
            continue
        run_up = (c.iloc[t - 1] / c.iloc[t - 61] - 1) * 100
        if run_up < 20:
            continue
        stock_gain = (c.iloc[t] / c.iloc[t - 1] - 1) * 100
        bg = bench_gain.get(dates.iloc[t], np.nan)
        if pd.isna(bg):
            continue
        excess = stock_gain - bg
        if excess > 0:
            continue  # 未跑输基准，不是利好不涨
        s_crowd = 40 if run_up >= 30 else 25
        s_react = 40 if excess <= -3 else 25 if excess <= -1 else 15
        s_candle = 20 if c.iloc[t] < o.iloc[t] else 10
        total = s_crowd + s_react + s_candle
        grade = "A" if total >= 70 else "B" if total >= 55 else "C"
        if grade == "C":
            continue
        # 闸门：事件后 1..20 日首次 READY
        ready_idx = None
        rejected = False
        pre_high = h.iloc[: t + 1].max()
        for d in range(t + 1, min(t + 21, n - 1)):
            if h.iloc[d] > pre_high:
                rejected = True
                break
            if c.iloc[d] < ma20.iloc[d] and ma20.iloc[d] < ma20.iloc[d - 20]:
                ready_idx = d
                break
        rec = {"code": code, "event": dates.iloc[t], "grade": grade, "run_up": run_up,
               "excess": excess, "ready": ready_idx is not None, "rejected": rejected}
        # 事件本身后续收益（对照组）
        if t + 40 < n:
            rec["ev_f20"] = (c.iloc[t + 20] / c.iloc[t] - 1) * 100
            rec["ev_f40"] = (c.iloc[t + 40] / c.iloc[t] - 1) * 100
        # READY 之后收益
        if ready_idx is not None and ready_idx + 20 < n:
            rec["r_f20"] = (c.iloc[ready_idx + 20] / c.iloc[ready_idx] - 1) * 100
            rec["r_f40"] = (c.iloc[ready_idx + 40] / c.iloc[ready_idx] - 1) * 100 if ready_idx + 40 < n else np.nan
        events.append(rec)

e = pd.DataFrame(events)
print(f"\n利好不涨事件(A/B): {len(e)} 个 | READY 确认: {int(e.ready.sum())} 个 | REJECT: {int(e.rejected.sum())} 个")

def stat(series, label):
    v = series.dropna()
    if len(v) < 5:
        print(f"{label}: {len(v)} 样本不足")
        return
    t = v.mean() / (v.std(ddof=1) / len(v) ** 0.5) if v.std(ddof=1) > 0 else 0
    print(f"{label}: {len(v)}次 | 均值 {v.mean():+.2f}% | 中位 {v.median():+.2f}% | 胜率 {(v > 0).mean() * 100:.0f}% | t={t:.2f}")

print("\n=== 对照组：事件后直接持有（不等待确认）===")
stat(e.ev_f20, "事件后20日")
stat(e.ev_f40, "事件后40日")
print("\n=== 实验组：READY 确认后进场 ===")
stat(e.r_f20, "READY后20日")
stat(e.r_f40, "READY后40日")
# 按日聚合（消聚集）
if e.r_f20.notna().any():
    byday = e.dropna(subset=["r_f20"]).groupby("event").r_f20.mean()
    t = byday.mean() / (byday.std(ddof=1) / len(byday) ** 0.5) if len(byday) > 1 and byday.std(ddof=1) > 0 else 0
    print(f"READY后20日（按事件日聚合）: {len(byday)}日 | 均值 {byday.mean():+.2f}% | t={t:.2f}")
e.to_csv("f:/tmp/events_contrarian.csv", index=False, encoding="utf-8-sig")
print("saved")
