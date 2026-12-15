"""次日开盘缺口概率预测（收盘后运行，条件频率法）。

状态特征（当日收盘后可得）：
- 震幅档: <1.5% / 1.5~3% / ≥3%
- 距30日低档: ≤5% / 5~15% / >15%
- 收盘位置档: ≤0.3 / 0.3~0.7 / ≥0.7（收盘在日内的位置）
- 前3日涨跌: 正/负
- 量能/30日均档: <0.8 / 0.8~1.2 / ≥1.2

分层查表：优先 (震幅×距30日低) 组合格；样本<30 退化为震幅档；再退化全样本基准。
输出 7 档缺口概率。仅为历史条件频率，非保证。

用法：
    python3 scripts/ashare/gap_forecast.py --output-dir reports/
输出：reports/ashare_gap_forecast_YYYYMMDD.{md,json}；恒退出 0。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[2]

BUCKETS = [
    (-np.inf, -1.5, "≤-1.5"),
    (-1.5, -1.0, "-1.5~-1"),
    (-1.0, -0.5, "-1~-0.5"),
    (-0.5, 0.5, "±0.5"),
    (0.5, 1.0, "0.5~1"),
    (1.0, 1.5, "1~1.5"),
    (1.5, np.inf, "≥1.5"),
]
BUCKET_LABELS = [b[2] for b in BUCKETS]

INDICES = [
    ("sh000001", "上证指数"),
    ("sz399006", "创业板指"),
    ("sh000688", "科创50"),
    ("sz399001", "深证成指"),
]
MIN_CELL = 30

def fetch_proxies() -> dict:
    """A50期货/YINN/YANG 快照（新浪免费接口）。"""
    import urllib.request

    url = "https://hq.sinajs.cn/list=hf_CHA50CFD,gb_yinn,gb_yang"
    req = urllib.request.Request(url, headers={"Referer": "https://finance.sina.com.cn"})
    raw = urllib.request.urlopen(req, timeout=10).read().decode("gbk", "replace")
    out: dict = {"a50_pct": None, "yinn_pct": None, "yang_pct": None}
    for line in raw.strip().split(";"):
        if "=" not in line:
            continue
        head, payload = line.split("=", 1)
        fields = payload.strip().strip('";').split(",")
        try:
            if "CHA50CFD" in head:
                price, prev = float(fields[0]), float(fields[8])
                if prev > 0:
                    out["a50_pct"] = round((price / prev - 1) * 100, 2)
            elif "gb_yinn" in head:
                out["yinn_pct"] = float(fields[2])
            elif "gb_yang" in head:
                out["yang_pct"] = float(fields[2])
        except (ValueError, IndexError):
            continue
    return out


def ensure_bars(path: Path, sym: str) -> pd.DataFrame:
    """读取日线；缺失或超过3天未更新时用腾讯源刷新（深证成指不在闸门刷新范围内）。"""
    need = not path.exists()
    if not need:
        try:
            last = pd.read_csv(path, usecols=["date"])["date"].iloc[-1]
            need = (pd.Timestamp.now().normalize() - pd.Timestamp(last)).days > 3
        except (ValueError, KeyError, OSError, IndexError):
            need = True
    if need:
        import akshare as ak

        df = ak.stock_zh_index_daily_tx(symbol=sym)
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, index=False)
    return pd.read_csv(path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)




def gap_bucket(g: float) -> str:
    for lo, hi, lbl in BUCKETS:
        if lo < g <= hi or (lo == -np.inf and g <= hi) or (hi == np.inf and g > lo):
            return lbl
    return "±0.5"


def _features(df: pd.DataFrame) -> pd.DataFrame:
    o, h, l, c = (df[k].astype(float) for k in ("open", "high", "low", "close"))
    v = df.get("amount", df.get("volume")).astype(float)
    pc = c.shift(1)
    feat = pd.DataFrame(
        {
            "amp": (h - l) / pc * 100,
            "cloc": (c - l) / (h - l).replace(0, np.nan),
            "r3": (c / c.shift(3) - 1) * 100,
            "dlo30": (c / l.shift(1).rolling(30).min() - 1) * 100,
            "vol30": v / v.shift(1).rolling(30).mean(),
            "next_gap": (o.shift(-1) / c - 1) * 100,
        }
    )
    return feat.dropna(subset=["next_gap", "amp", "cloc", "r3", "dlo30", "vol30"])


def _buckets_of(row: pd.Series) -> dict:
    amp = row["amp"]
    amp_b = "≥3" if amp >= 3 else ("1.5~3" if amp >= 1.5 else "<1.5")
    d30 = row["dlo30"]
    d30_b = ">15" if d30 > 15 else ("5~15" if d30 > 5 else "≤5")
    cloc_b = "≥0.7" if row["cloc"] >= 0.7 else ("0.3~0.7" if row["cloc"] > 0.3 else "≤0.3")
    r3_b = "+" if row["r3"] > 0 else "-"
    v30 = row["vol30"]
    v30_b = "≥1.2" if v30 >= 1.2 else ("0.8~1.2" if v30 >= 0.8 else "<0.8")
    return {
        "amp_bucket": amp_b,
        "dist30_bucket": d30_b,
        "cloc_bucket": cloc_b,
        "r3_sign": r3_b,
        "vol30_bucket": v30_b,
    }


def state_of(bars: pd.DataFrame) -> dict:
    feat = _features(bars)
    if feat.empty:
        return {
            "amp_bucket": "1.5~3",
            "dist30_bucket": "5~15",
            "cloc_bucket": "0.3~0.7",
            "r3_sign": "+",
            "vol30_bucket": "0.8~1.2",
        }
    # 末行特征（次日缺口未知的那一行）：用原始 bars 末行重算
    o, h, l, c = (bars[k].astype(float) for k in ("open", "high", "low", "close"))
    v = bars.get("amount", bars.get("volume")).astype(float)
    i = len(bars) - 1
    row = pd.Series(
        {
            "amp": (h.iloc[i] - l.iloc[i]) / c.iloc[i - 1] * 100,
            "cloc": (c.iloc[i] - l.iloc[i]) / (h.iloc[i] - l.iloc[i]) if h.iloc[i] > l.iloc[i] else 0.5,
            "r3": (c.iloc[i] / c.iloc[i - 3] - 1) * 100,
            "dlo30": (c.iloc[i] / l.iloc[max(0, i - 30) : i].min() - 1) * 100,
            "vol30": v.iloc[i] / v.iloc[max(0, i - 30) : i].mean(),
        }
    )
    return _buckets_of(row)


def _probs(gaps: pd.Series) -> dict:
    counts = {}
    total = len(gaps)
    for lo, hi, lbl in BUCKETS:
        n = int(((gaps > lo) & (gaps <= hi)).sum())
        counts[lbl] = round(n / total, 3)
    return counts


def forecast(bars: pd.DataFrame) -> dict:
    feat = _features(bars)
    if len(feat) < 100:
        return {
            "probs": {lbl: round(1 / len(BUCKETS), 3) for lbl in BUCKET_LABELS},
            "cell": "样本不足",
            "n": len(feat),
            "fallback": "base",
            "p_up_05": 0.11,
            "p_down_05": 0.12,
        }
    st = state_of(bars)
    for col in ("amp", "dlo30", "cloc", "r3", "vol30"):
        feat[f"{col}_b"] = None
    feat["amp_b"] = np.where(feat.amp >= 3, "≥3", np.where(feat.amp >= 1.5, "1.5~3", "<1.5"))
    feat["dlo30_b"] = np.where(feat.dlo30 > 15, ">15", np.where(feat.dlo30 > 5, "5~15", "≤5"))

    cell_mask = (feat.amp_b == st["amp_bucket"]) & (feat.dlo30_b == st["dist30_bucket"])
    if int(cell_mask.sum()) >= MIN_CELL:
        sample, fallback, n_used = feat[cell_mask], "none", int(cell_mask.sum())
        cell = f"{st['amp_bucket']}×{st['dist30_bucket']}"
    elif int((feat.amp_b == st["amp_bucket"]).sum()) >= MIN_CELL:
        m = feat.amp_b == st["amp_bucket"]
        sample, fallback, n_used = feat[m], "amp", int(m.sum())
        cell = f"{st['amp_bucket']}×{st['dist30_bucket']}→退震幅档"
    else:
        sample, fallback, n_used = feat, "base", len(feat)
        cell = "全样本基准"
    probs = _probs(sample["next_gap"])
    p_up = sum(probs[lbl] for lbl in ("0.5~1", "1~1.5", "≥1.5"))
    p_down = sum(probs[lbl] for lbl in ("≤-1.5", "-1.5~-1", "-1~-0.5"))
    return {
        "probs": probs,
        "cell": cell,
        "n": n_used,
        "fallback": fallback,
        "p_up_05": round(p_up, 3),
        "p_down_05": round(p_down, 3),
        "state": st,
    }


def render_markdown(results: dict[str, dict], date_str: str, proxies: dict | None = None) -> str:
    lines = [
        f"# 明日开盘缺口概率（{date_str} 收盘后）",
        "",
        "> 条件频率法：按当日震幅档×距30日低档分层查表（样本<30退化），"
        "输出次日开盘缺口 7 档概率。历史频率非保证，仅作开盘准备参考。",
        "",
    ]
    if proxies:
        lines += [
            f"> 外盘中国资产快照（{datetime.now():%H:%M}）：A50期货 "
            f"{proxies.get('a50_pct') if proxies.get('a50_pct') is not None else '—'}%"
            f"｜YINN {proxies.get('yinn_pct') if proxies.get('yinn_pct') is not None else '—'}%"
            f"｜YANG {proxies.get('yang_pct') if proxies.get('yang_pct') is not None else '—'}%"
            "（此刻为收盘同步值，无隔夜信息；YINN隔夜映射与更完整的调整在明晨 09:26 盘前卡更新）",
            "",
        ]
    for name, r in results.items():
        st = r.get("state", {})
        lines += [
            f"## {name}",
            "",
            f"状态: 震幅{r.get('state', {}).get('amp_bucket', '?')} | 距30低{st.get('dist30_bucket', '?')}"
            f" | 收盘位置{st.get('cloc_bucket', '?')} | 前3日{st.get('r3_sign', '?')}"
            f" | 量能{st.get('vol30_bucket', '?')}"
            f"（查表格: {r['cell']}，样本 {r['n']}，数据截止 {r.get('data_date', '?')}）",
            "",
            "| 缺口档 | ≤-1.5 | -1.5~-1 | -1~-0.5 | ±0.5 | 0.5~1 | 1~1.5 | ≥1.5 |",
            "|---|---|---|---|---|---|---|---|",
            "| 概率 | "
            + " | ".join(f"{r['probs'][lbl] * 100:.0f}%" for lbl in BUCKET_LABELS)
            + " |",
            "",
            f"→ 高开≥0.5%: **{r['p_up_05'] * 100:.0f}%** | 低开≤-0.5%: **{r['p_down_05'] * 100:.0f}%**",
            "",
        ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="次日开盘缺口概率预测")
    parser.add_argument("--output-dir", default=str(_REPO_ROOT / "reports"))
    parser.add_argument("--bars-dir", default=str(_REPO_ROOT / "data" / "ashare" / "index_bars"))
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    results: dict[str, dict] = {}
    for sym, name in INDICES:
        p = Path(args.bars_dir) / f"{sym}.csv"
        bars = ensure_bars(p, sym)
        out = forecast(bars)
        out["data_date"] = str(bars["date"].iloc[-1].date())
        results[name] = out

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    proxies = None
    try:
        proxies = fetch_proxies()
    except Exception as exc:  # noqa: BLE001
        print(f"警告: 外盘中国资产获取失败（{str(exc)[:50]}）", file=sys.stderr)
    md = render_markdown(results, date_str, proxies)
    (out_dir / f"ashare_gap_forecast_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_gap_forecast_{date_str}.json").write_text(
        json.dumps({"date": date_str, "indices": results}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_gap_forecast_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())