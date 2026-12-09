"""量价位置矩阵观察哨（仅报告，不产生交易建议）。

矩阵规则（上证 36 年全历史数据验证，t 值显著）：
- 价格位置（相对 120 日高/低点）：
  - HIGH_DROP：距高点 <-5%（高位下跌区，派发风险）
  - MID：中位区（距高点 ≥-5% 且距低点 >5%）—— 黄金买点区（+5.6~6.2%/胜率65-77%）
  - LOW_BOUNCE：距低点 ≤5%（低位反弹区）
- 量能档位（120 日量比分位）：
  - LOW：量比 <20% 分位（缩量）/ HIGH：>80% 分位（放量）/ MID：其余
- 买点判定（数据验证过的正期望组合）：
  - BUY：MID 区任意量能 / LOW_BOUNCE + HIGH 量（低位放量出清 +6.31%/61%/t=2.76）
  - AVOID：LOW_BOUNCE + LOW 量（阴跌中继）/ HIGH_DROP + LOW 量（派发中继）
  - WATCH：其余

用法：
    python3 scripts/ashare/volume_regime_matrix.py --output-dir reports/
输出：reports/ashare_volume_regime_YYYYMMDD.{md,json}；恒退出 0（观察哨不阻断链路）。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[2]

WIN = 120
HIGH_DROP_TH = -5.0   # 距高点 <-5% → 高位下跌区
LOW_BOUNCE_TH = 5.0   # 距低点 ≤5% → 低位反弹区
VOL_LOW_Q = 0.20      # 量比 <20% 分位 → 缩量
VOL_HIGH_Q = 0.80     # 量比 >80% 分位 → 放量

INDICES = [
    ("sh000001", "上证指数", str(_REPO_ROOT / "data" / "ashare" / "index_bars" / "sh000001.csv")),
    ("sz399006", "创业板指", str(_REPO_ROOT / "data" / "ashare" / "index_bars" / "sz399006.csv")),
    ("sh000688", "科创50", str(_REPO_ROOT / "data" / "ashare" / "index_bars" / "sh000688.csv")),
]

RULE_TEXT = (
    "矩阵（上证36年验证）：MID 区任意量能后20日 +5.6~6.2%/胜率65-77%（黄金买点）；"
    "LOW_BOUNCE+HIGH 量 +6.31%/61%/t=2.76（低位放量出清）；"
    "LOW_BOUNCE+LOW 量 +0.52%/42%（阴跌中继，回避）；HIGH_DROP+LOW 量 +0.52%/45%（派发中继，回避）。"
    "仅观察哨，不构成交易建议。"
)

REGION_NAMES = {"HIGH_DROP": "高位下跌区", "MID": "中位区", "LOW_BOUNCE": "低位反弹区"}
TIER_NAMES = {"LOW": "缩量", "MID": "平量", "HIGH": "放量"}
ACTION_BANNERS = {
    "BUY": "🟢 **BUY：量价矩阵进入买点区**",
    "AVOID": "🔴 AVOID：量价矩阵提示回避（中继风险）",
    "WATCH": "⚪ WATCH：观望",
}


def _normalize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "amount" not in df.columns and "volume" in df.columns:
        df = df.rename(columns={"volume": "amount"})
    return df


def price_region(df: pd.DataFrame, win: int = WIN) -> str:
    """评估最新一根 K 线的价格位置（相对 win 日高/低点，无前视）。"""
    df = _normalize(df).sort_values("date").reset_index(drop=True)
    close = df["close"].astype(float)
    i = len(df) - 1
    high_ref = close.shift(1).rolling(win).max().iloc[i]
    low_ref = close.shift(1).rolling(win).min().iloc[i]
    if pd.isna(high_ref) or pd.isna(low_ref):
        return "MID"
    from_high = (close.iloc[i] / high_ref - 1) * 100
    from_low = (close.iloc[i] / low_ref - 1) * 100
    if from_high < HIGH_DROP_TH and from_low > LOW_BOUNCE_TH:
        return "HIGH_DROP"
    if from_low <= LOW_BOUNCE_TH:
        return "LOW_BOUNCE"
    return "MID"


def volume_tier(df: pd.DataFrame, win: int = WIN) -> str:
    """评估最新一根 K 线的量能档位（win 日量比分位，无前视）。"""
    df = _normalize(df).sort_values("date").reset_index(drop=True)
    amount = df["amount"].astype(float)
    i = len(df) - 1
    vol_ref = amount.shift(1).rolling(win).mean().iloc[i]
    if pd.isna(vol_ref) or vol_ref == 0:
        return "MID"
    # 量比分位：用历史量比序列的分位数（无前视，不含当日及之后）
    vr = amount / amount.shift(1).rolling(win).mean()
    valid_vr = vr.iloc[win:i].dropna()  # 历史量比（win 到 i-1，不含当日）
    if len(valid_vr) < 20:  # 历史量比不足 20 根，分位无意义
        return "MID"
    q_low = valid_vr.quantile(VOL_LOW_Q)
    q_high = valid_vr.quantile(VOL_HIGH_Q)
    today_vr = vr.iloc[i]
    if pd.isna(today_vr):
        return "MID"
    if today_vr < q_low:
        return "LOW"
    if today_vr >= q_high:
        return "HIGH"
    return "MID"


def evaluate(df: pd.DataFrame, win: int = WIN) -> dict:
    """评估最新 K 线的量价矩阵状态与买点判定。"""
    df = _normalize(df).sort_values("date").reset_index(drop=True)
    close = df["close"].astype(float)
    amount = df["amount"].astype(float)
    i = len(df) - 1
    region = price_region(df, win)
    tier = volume_tier(df, win)
    vol_ref = amount.shift(1).rolling(win).mean().iloc[i]
    vol_ratio = float(amount.iloc[i] / vol_ref) if vol_ref and not pd.isna(vol_ref) else 0.0
    high_ref = close.shift(1).rolling(win).max().iloc[i]
    low_ref = close.shift(1).rolling(win).min().iloc[i]
    dist_high = float((close.iloc[i] / high_ref - 1) * 100) if not pd.isna(high_ref) else None
    dist_low = float((close.iloc[i] / low_ref - 1) * 100) if not pd.isna(low_ref) else None

    # 矩阵买点判定
    if region == "MID":
        action = "BUY"
    elif region == "LOW_BOUNCE" and tier == "HIGH":
        action = "BUY"
    elif region == "LOW_BOUNCE" and tier == "LOW":
        action = "AVOID"
    elif region == "HIGH_DROP" and tier == "LOW":
        action = "AVOID"
    else:
        action = "WATCH"

    return {
        "date": str(pd.Timestamp(df["date"].iloc[i]).date()),
        "close": float(close.iloc[i]),
        "price_region": region,
        "volume_tier": tier,
        "vol_ratio": round(vol_ratio, 2),
        "dist_to_high_pct": round(dist_high, 2) if dist_high is not None else None,
        "dist_to_low_pct": round(dist_low, 2) if dist_low is not None else None,
        "action": action,
    }


def render_markdown(states: list[dict], date_str: str) -> str:
    lines = [
        f"# 量价位置矩阵观察哨（{date_str}）",
        "",
        "> 矩阵：价格位置（120日高/低点）× 量能档位（120日量比分位）→ 买点/回避判定。",
        "",
    ]
    for st in states:
        banner = ACTION_BANNERS[st["action"]]
        lines += [
            f"## {st['index_name']}",
            "",
            f"> {banner}",
            "",
            f"- 数据日：{st['date']}｜收盘 {st['close']}",
            f"- 价格位置：{REGION_NAMES[st['price_region']]}"
            f"（距120日高点 {st['dist_to_high_pct']}%，距120日低点 {st['dist_to_low_pct']}%）",
            f"- 量能档位：{TIER_NAMES[st['volume_tier']]}（量比 {st['vol_ratio']}）",
            "",
        ]
    lines += [f"> {RULE_TEXT}", ""]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="量价位置矩阵观察哨")
    parser.add_argument("--output-dir", default=str(_REPO_ROOT / "reports"))
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    states: list[dict] = []
    for code, name, path in INDICES:
        p = Path(path)
        if not p.exists():
            print(f"警告: 缺 {name} 日线 {p}，跳过", file=sys.stderr)
            continue
        df = pd.read_csv(p, parse_dates=["date"])
        st = evaluate(df)
        st["index_name"] = name
        states.append(st)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(states, date_str)
    (out_dir / f"ashare_volume_regime_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_volume_regime_{date_str}.json").write_text(
        json.dumps(states, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_volume_regime_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
