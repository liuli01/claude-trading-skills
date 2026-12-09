"""科创50 恐慌出清观察哨（仅报告，不产生交易建议）。

信号口径（scalp_sim 回测验证过的唯一存活组合）：
- 120 日低位：收盘 ≤ 前 120 日最低收盘 ×1.05（±5% 带宽，t 最稳健档）
- 盘中恐慌：当日最低价 ≤ 前收 ×0.97（盘中触 -3%）
- 放量：成交额/成交量比值 ≥1.2（前 20 日均量，恐慌出清）
回测：9 笔、胜率 78%、均值 +2.15%、t=2.83、最差 -0.9%；科创100/上证50/
创业板均不复现。年触发约 1.5 次，仅作观察哨 + 微型仓位试验参考。

三态：
- TRIGGERED：今日完整触发
- NEAR：低位满足且盘中 low ≤ 前收×0.985（-1.5%，接近触发）——预警
- QUIET：其余

用法：
    python3 scripts/ashare/kc50_panic_watch.py --output-dir reports/
输出：reports/ashare_kc50_panic_watch_YYYYMMDD.{md,json}；恒退出 0（观察哨不阻断链路）。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT / "scripts" / "ashare" / "backtest"))

from scalp_sim import find_intraday_signals  # noqa: E402

LOW_WIN = 120
LOW_BAND = 0.05  # 回测最稳健档（t=2.83）
TRIGGER_TH = -3.0
NEAR_TH = -1.5  # 接近触发的预警阈值
VOL_TH = 1.2
VOL_WIN = 20

RULE_TEXT = (
    "规则：科创50 120日低位（±5%）+ 盘中-3% + 量比≥1.2。"
    "回测 9 笔、胜率 78%、均值 +2.15%、t=2.83（上证/创业板/上证50/科创100 均证伪）。"
    "仅观察哨：触发时如需参与仅限微型仓位 ETF 试验，本报告不构成交易建议。"
)


def _normalize(df: pd.DataFrame) -> pd.DataFrame:
    """链路缓存列名 volume → amount（scalp_sim 口径）。"""
    df = df.copy()
    if "amount" not in df.columns and "volume" in df.columns:
        df = df.rename(columns={"volume": "amount"})
    return df


def evaluate(df: pd.DataFrame) -> dict:
    """评估最新一根 K 线的观察哨状态。"""
    df = _normalize(df).sort_values("date").reset_index(drop=True)
    close = df["close"].astype(float)
    low = df["low"].astype(float)
    amount = df["amount"].astype(float)
    prev_close = close.shift(1)
    low_ref = prev_close.rolling(LOW_WIN).min()
    vol_ref = amount.shift(1).rolling(VOL_WIN).mean()

    sig = find_intraday_signals(
        df, low_win=LOW_WIN, low_band=LOW_BAND, trigger_th=TRIGGER_TH, vol_th=VOL_TH
    )
    i = len(df) - 1
    low_position_ok = bool(close.iloc[i] <= low_ref.iloc[i] * (1 + LOW_BAND))
    vol_ratio = float(amount.iloc[i] / vol_ref.iloc[i]) if vol_ref.iloc[i] else 0.0
    dist_to_low = float((close.iloc[i] / low_ref.iloc[i] - 1) * 100) if low_ref.iloc[i] else None
    intraday_drop = float((low.iloc[i] / prev_close.iloc[i] - 1) * 100)

    trigger_idx = list(sig[sig].index)
    last_trigger = trigger_idx[-1] if trigger_idx else None
    days_since = (i - last_trigger) if last_trigger is not None else None

    if last_trigger == i:
        state = "TRIGGERED"
    elif low_position_ok and low.iloc[i] <= prev_close.iloc[i] * (1 + NEAR_TH / 100):
        state = "NEAR"
    else:
        state = "QUIET"

    return {
        "state": state,
        "date": str(pd.Timestamp(df["date"].iloc[i]).date()),
        "close": float(close.iloc[i]),
        "intraday_drop_pct": round(intraday_drop, 2),
        "low_position_ok": low_position_ok,
        "dist_to_low_pct": round(dist_to_low, 2) if dist_to_low is not None else None,
        "vol_ratio": round(vol_ratio, 2),
        "days_since_trigger": days_since,
        "last_trigger_date": (
            str(pd.Timestamp(df["date"].iloc[last_trigger]).date())
            if last_trigger is not None
            else None
        ),
    }


def render_markdown(st: dict, date_str: str) -> str:
    banner = {
        "TRIGGERED": "🚨 **TRIGGERED：恐慌出清信号触发**（回测组：胜率78%/均值+2.15%，仅观察哨）",
        "NEAR": "👀 NEAR：低位满足且盘中接近 -3% 触发线，留意放量",
        "QUIET": "⚪ QUIET：无触发",
    }[st["state"]]
    last = st["last_trigger_date"] or "无"
    since = "—" if st["days_since_trigger"] is None else f"{st['days_since_trigger']} 个交易日前"
    lines = [
        f"# 科创50 恐慌出清观察哨（{date_str}）",
        "",
        f"> {banner}",
        "",
        f"- 数据日：{st['date']}｜收盘 {st['close']}",
        f"- 盘中跌幅：{st['intraday_drop_pct']}%（触发线 -3.0%，预警线 -1.5%）",
        f"- 低位条件：{'✅ 满足' if st['low_position_ok'] else '❌ 不满足'}"
        f"（距 120 日低点 {st['dist_to_low_pct']}%）",
        f"- 量比：{st['vol_ratio']}（阈值 1.2）",
        f"- 上次触发：{last}（{since}）",
        "",
        f"> {RULE_TEXT}",
        "",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="科创50 恐慌出清观察哨")
    parser.add_argument(
        "--bars-file",
        default=str(_REPO_ROOT / "data" / "ashare" / "index_bars" / "sh000688.csv"),
    )
    parser.add_argument("--output-dir", default=str(_REPO_ROOT / "reports"))
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    path = Path(args.bars_file)
    if not path.exists():
        print(f"警告: 缺科创50日线 {path}，观察哨跳过", file=sys.stderr)
        return 0  # 观察哨缺数据不阻断链路
    df = pd.read_csv(path, parse_dates=["date"])
    st = evaluate(df)
    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(st, date_str)
    (out_dir / f"ashare_kc50_panic_watch_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_kc50_panic_watch_{date_str}.json").write_text(
        json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_kc50_panic_watch_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
