"""A股 ETF 期权助手 CLI：QVIX regime + 50ETF 期权链 ATM 跨式（简化版）。

用法：
    python3 skills/ashare-options-assistant/scripts/options_assistant.py --output-dir reports/
    python3 skills/ashare-options-assistant/scripts/options_assistant.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_options_assistant_YYYYMMDD.{md,json}
退出码：0 成功；1 无可用数据；2 缺少依赖。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import options_math as om

_QVIX = {
    "50etf": ("50ETF QVIX", "index_option_50etf_qvix"),
    "300etf": ("300ETF QVIX", "index_option_300etf_qvix"),
    "500etf": ("500ETF QVIX", "index_option_500etf_qvix"),
    "cyb": ("创业板 QVIX", "index_option_cyb_qvix"),
    "kcb": ("科创50 QVIX", "index_option_kcb_qvix"),
}


def _compute_qvix(series: pd.Series, window: int = 250) -> dict | None:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) == 0:
        return None
    tail = s.tail(window)
    last = float(tail.iloc[-1])
    pct = om.percentile(tail.to_numpy(float), last)
    return {"value": round(last, 2), "percentile": pct, "regime": om.qvix_regime(pct)}


def _end_month_candidates(today: datetime) -> list[str]:
    out = []
    y, m = today.year, today.month
    for _ in range(4):
        out.append(f"{y % 100:02d}{m:02d}")
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def render_markdown(
    qvix: dict, straddle: dict | None, chain_rows: int, date_str: str, month: str
) -> str:
    lines = [
        f"# A股期权助手（{date_str}）",
        "",
        "> QVIX = 期权隐含波动率指数（分位越高越恐慌）；"
        "ATM 跨式按 put-call parity 识别（不依赖标的现价）。",
        "",
    ]
    if qvix:
        lines += ["## QVIX Regime", "", "| 指数 | 最新 | 250日分位 | 状态 |", "|---|---|---|---|"]
        for name, row in qvix.items():
            lines.append(
                f"| {_QVIX[name][0]} | {row['value']} | {row['percentile']} | {row['regime']} |"
            )
        lines.append("")
    if straddle:
        lines += [
            f"## 50ETF 期权链（到期月 {month}，{chain_rows} 个合约）",
            "",
            "| ATM行权价 | Call | Put | 跨式成本 | 上盈亏平衡 | 下盈亏平衡 | 隐含远期 |",
            "|---|---|---|---|---|---|---|",
            f"| {straddle['strike']} | {straddle['call_price']} | {straddle['put_price']} "
            f"| {straddle['straddle_cost']} | {straddle['breakeven_up']} "
            f"| {straddle['breakeven_down']} | {straddle['implied_forward']} |",
            "",
            f"> 最大亏损 = 跨式成本 {straddle['max_loss']}（每份合约）；"
            "上涨或下跌超过盈亏平衡才盈利，适合预期大波动但方向不明时。",
        ]
    else:
        lines += ["期权链不可用（接口拒连或该到期月无合约）。"]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股期权助手（QVIX + ATM 跨式）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--fixture-dir", help="离线模式：chain.csv + qvix_*.csv")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    qvix: dict = {}
    straddle = None
    chain_rows = 0
    month = ""

    if args.fixture_dir:
        fix = Path(args.fixture_dir)
        for key in _QVIX:
            path = fix / f"qvix_{key}.csv"
            if path.exists():
                df = pd.read_csv(path)
                row = _compute_qvix(df["close"])
                if row:
                    qvix[key] = row
        chain_path = fix / "chain.csv"
        if chain_path.exists():
            chain = om.parse_chain(pd.read_csv(chain_path))
            chain_rows = len(chain)
            straddle = om.atm_straddle(chain)
    else:
        try:
            import akshare as ak
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-options-assistant/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        for key, (_name, fn) in _QVIX.items():
            try:
                df = getattr(ak, fn)()
                row = _compute_qvix(df["close"])
                if row:
                    qvix[key] = row
            except Exception as exc:
                print(f"警告: {fn} 获取失败（{exc}）", file=sys.stderr)
        chain = None
        for m in _end_month_candidates(datetime.now()):
            try:
                raw = ak.option_finance_board(symbol="华夏上证50ETF期权", end_month=m)
                if raw is not None and not raw.empty:
                    chain, month = raw, m
                    break
            except Exception:
                continue
        if chain is not None:
            parsed = om.parse_chain(chain)
            chain_rows = len(parsed)
            straddle = om.atm_straddle(parsed)

    if not qvix and straddle is None:
        print("错误: QVIX 与期权链均不可用", file=sys.stderr)
        return 1

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(qvix, straddle, chain_rows, date_str, month or "N/A")
    (out_dir / f"ashare_options_assistant_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "qvix": qvix,
        "straddle": straddle,
        "chain_rows": chain_rows,
        "end_month": month,
    }
    (out_dir / f"ashare_options_assistant_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_options_assistant_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
