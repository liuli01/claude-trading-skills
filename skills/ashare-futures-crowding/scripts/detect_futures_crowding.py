"""股指期货拥挤度 CLI（COT 替代）：IF/IC/IH/IM 持仓量分位 + 基差 + QVIX 分位。

用法：
    python3 skills/ashare-futures-crowding/scripts/detect_futures_crowding.py --output-dir reports/
    python3 skills/ashare-futures-crowding/scripts/detect_futures_crowding.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_futures_crowding_YYYYMMDD.{md,json}
退出码：0 成功；1 数据不可用；2 缺少依赖。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crowding_math as cm

_REPO_ROOT = Path(__file__).resolve().parents[3]
GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
SPECS = {
    "if": {
        "contract": "IF",
        "future": "IF0",
        "spot": "sh000300",
        "qvix": "index_option_300etf_qvix",
        "spot_name": "沪深300",
    },
    "ic": {
        "contract": "IC",
        "future": "IC0",
        "spot": "sh000905",
        "qvix": "index_option_500etf_qvix",
        "spot_name": "中证500",
    },
    "ih": {
        "contract": "IH",
        "future": "IH0",
        "spot": "sh000016",
        "qvix": "index_option_50etf_qvix",
        "spot_name": "上证50",
    },
    "im": {
        "contract": "IM",
        "future": "IM0",
        "spot": "sh000852",
        "qvix": "index_option_1000index_qvix",
        "spot_name": "中证1000",
    },
}


def _load_json(path: Path | None) -> dict | None:
    if path and path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def compute_metrics(
    df: pd.DataFrame, contract: str, spot_name: str, window: int = 250
) -> dict | None:
    df = df.dropna(subset=["futures_close", "spot_close"]).sort_values("date")
    if len(df) < 30:
        return None
    tail = df.tail(window)
    oi_series = tail["oi"].dropna()
    qv_series = tail["qvix"].dropna()
    oi_last = float(oi_series.iloc[-1]) if len(oi_series) else float("nan")
    qvix_last = float(qv_series.iloc[-1]) if len(qv_series) else float("nan")
    oi_pct = cm.percentile(oi_series.to_numpy(float), oi_last) if len(oi_series) else 50.0
    qvix_pct = cm.percentile(qv_series.to_numpy(float), qvix_last) if len(qv_series) else 50.0
    basis = cm.basis_pct(float(df["futures_close"].iloc[-1]), float(df["spot_close"].iloc[-1]))
    sig = cm.signal(oi_pct, basis, qvix_pct)
    return {
        "contract": contract,
        "spot_name": spot_name,
        "date": str(pd.Timestamp(df["date"].iloc[-1]).date()),
        "future_close": round(float(df["futures_close"].iloc[-1]), 2),
        "spot_close": round(float(df["spot_close"].iloc[-1]), 2),
        "basis_pct": round(basis, 2),
        "oi": round(oi_last, 0),
        "oi_percentile": oi_pct,
        "qvix": round(qvix_last, 2) if qvix_last == qvix_last else None,
        "qvix_percentile": qvix_pct,
        "score": cm.crowding_score(oi_pct, qvix_pct, basis),
        "signal": sig,
        "advice": cm.advice(sig),
    }


def render_markdown(rows: list[dict], gate: dict | None, date_str: str) -> str:
    lines = [f"# A股股指期货拥挤度（{date_str}）", ""]
    if gate:
        lines += [f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）", ""]
    lines += [
        "> 持仓量 250 日分位 + 基差（期货/现货−1）+ QVIX 250 日分位。"
        "信号：EXTREME_FEAR / CROWDED_SHORT / CROWDED_LONG / NEUTRAL。",
        "",
        "| 合约 | 现货 | 期货 | 基差% | 持仓 | OI分位 | QVIX | QVIX分位 | 拥挤分 | 信号 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['contract']} | {r['spot_name']} | {r['future_close']} | {r['basis_pct']:+} "
            f"| {int(r['oi'])} | {r['oi_percentile']} | {r['qvix']} | {r['qvix_percentile']} "
            f"| {r['score']} | {r['signal']} |"
        )
    if rows:
        lines += ["", "## 解读", ""]
        for r in rows:
            lines.append(f"- **{r['contract']}**：{r['advice']}")
    return "\n".join(lines) + "\n"


def _fetch_bundle(ak, spec: dict) -> pd.DataFrame:
    fut = ak.futures_main_sina(symbol=spec["future"])
    fut = fut.rename(columns={"日期": "date", "收盘价": "futures_close", "持仓量": "oi"})
    fut["date"] = pd.to_datetime(fut["date"])
    spot = ak.stock_zh_index_daily_tx(symbol=spec["spot"])
    spot = spot.rename(columns={"close": "spot_close"})
    spot["date"] = pd.to_datetime(spot["date"])
    qvix = getattr(ak, spec["qvix"])()
    qvix = qvix.rename(columns={"close": "qvix"})
    qvix["date"] = pd.to_datetime(qvix["date"])
    merged = pd.merge(
        fut[["date", "futures_close", "oi"]], spot[["date", "spot_close"]], on="date", how="inner"
    )
    merged = pd.merge(merged, qvix[["date", "qvix"]], on="date", how="left")
    return merged


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股股指期货拥挤度（COT 替代）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--gate-file", default=str(GATE_STATE_FILE))
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument(
        "--fixture-dir", help="离线模式：if/ic/ih/im.csv（date/futures_close/oi/spot_close/qvix）"
    )
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    rows: list[dict] = []
    if args.fixture_dir:
        for key, spec in SPECS.items():
            path = Path(args.fixture_dir) / f"{key}.csv"
            if not path.exists():
                continue
            df = pd.read_csv(path)
            df["date"] = pd.to_datetime(df["date"])
            row = compute_metrics(df, spec["contract"], spec["spot_name"])
            if row:
                rows.append(row)
    else:
        try:
            import akshare as ak
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-futures-crowding/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        for _key, spec in SPECS.items():
            try:
                df = _fetch_bundle(ak, spec)
            except Exception as exc:
                print(f"警告: {spec['contract']} 数据获取失败（{exc}）", file=sys.stderr)
                continue
            row = compute_metrics(df, spec["contract"], spec["spot_name"])
            if row:
                rows.append(row)

    if not rows:
        print("错误: 没有可用的期货/现货数据", file=sys.stderr)
        return 1

    gate = None if args.no_gate else _load_json(Path(args.gate_file))
    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(rows, gate, date_str)
    (out_dir / f"ashare_futures_crowding_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "gate": gate, "contracts": rows}
    (out_dir / f"ashare_futures_crowding_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_futures_crowding_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
