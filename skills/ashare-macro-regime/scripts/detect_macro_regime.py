"""A股宏观 Regime 检测 CLI：六因子投票（趋势/大小盘/成长价值/利率/期限利差/量能）。

用法：
    python3 skills/ashare-macro-regime/scripts/detect_macro_regime.py --output-dir reports/
    python3 skills/ashare-macro-regime/scripts/detect_macro_regime.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_macro_regime_YYYYMMDD.{md,json}
退出码：0 成功；1 数据不可用；2 缺少依赖。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import macro_math as mm

_REPO_ROOT = Path(__file__).resolve().parents[3]
CACHE_DIR = _REPO_ROOT / "data" / "ashare" / "macro"
GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
CACHE_TTL_SECONDS = 86400
SYMBOLS = {"csi300": "sh000300", "csi1000": "sh000852", "chinext": "sz399006"}


def _load_json(path: Path | None) -> dict | None:
    if path and path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def _cached_fetch(name: str, fetcher):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{name}.csv"
    if path.exists() and (time.time() - path.stat().st_mtime) < CACHE_TTL_SECONDS:
        try:
            return pd.read_csv(path)
        except Exception:
            pass
    df = fetcher()
    if df is not None and not df.empty:
        df.to_csv(path, index=False)
    return df


def _fetch_index(ak, symbol: str) -> pd.DataFrame | None:
    try:
        df = ak.stock_zh_index_daily_tx(symbol=symbol)
        df["date"] = pd.to_datetime(df["date"])
        return df
    except Exception as e:
        print(f"警告: {symbol} 指数获取失败（{e}）", file=sys.stderr)
        return None


def _fetch_yields(ak) -> pd.DataFrame | None:
    try:
        start = (pd.Timestamp.now() - pd.Timedelta(days=900)).strftime("%Y%m%d")
        df = ak.bond_zh_us_rate(start_date=start)
        df["日期"] = pd.to_datetime(df["日期"])
        return df
    except Exception as e:
        print(f"警告: 国债收益率获取失败（{e}）", file=sys.stderr)
        return None


def compute_states(
    csi300: pd.DataFrame, csi1000: pd.DataFrame, chinext: pd.DataFrame, yields: pd.DataFrame | None
) -> dict:
    def _dated(df: pd.DataFrame | None) -> pd.DataFrame | None:
        if df is None or df.empty:
            return df
        out = df.copy()
        if "date" in out.columns:
            out["date"] = pd.to_datetime(out["date"])
        return out

    csi300, csi1000, chinext = _dated(csi300), _dated(csi1000), _dated(chinext)
    a = csi300.sort_values("date")
    states = {
        "trend": mm.trend_state(a["close"].to_numpy(float)),
        "size": 0,
        "growth": 0,
        "rate": 0,
        "curve": 0,
        "volume": mm.volume_state(a["amount"].to_numpy(float)) if "amount" in a.columns else 0,
    }
    if csi1000 is not None and not csi1000.empty:
        b = csi1000.sort_values("date")
        merged = pd.merge(
            a[["date", "close"]], b[["date", "close"]], on="date", suffixes=("_300", "_1000")
        )
        if len(merged) > 21:
            states["size"] = mm.ratio_state(
                merged["close_1000"].to_numpy(float), merged["close_300"].to_numpy(float)
            )
    if chinext is not None and not chinext.empty:
        c = chinext.sort_values("date")
        merged = pd.merge(
            a[["date", "close"]], c[["date", "close"]], on="date", suffixes=("_300", "_cyb")
        )
        if len(merged) > 21:
            states["growth"] = mm.ratio_state(
                merged["close_cyb"].to_numpy(float), merged["close_300"].to_numpy(float)
            )
    if yields is not None and not yields.empty:
        y = yields.sort_values("日期")
        if "中国国债收益率10年" in y.columns:
            states["rate"] = mm.rate_state(y["中国国债收益率10年"].to_numpy(float))
        if {"中国国债收益率10年", "中国国债收益率2年"} <= set(y.columns):
            spread = (y["中国国债收益率10年"] - y["中国国债收益率2年"]).to_numpy(float)
            states["curve"] = mm.rate_state(spread)
    return states


def render_markdown(states: dict, result: dict, date_str: str, gate: dict | None) -> str:
    labels = {
        "trend": "沪深300 趋势（vs MA200）",
        "size": "大小盘（中证1000/沪深300 20日）",
        "growth": "成长价值（创业板/沪深300 20日）",
        "rate": "10Y 国债收益率 20日（bp）",
        "curve": "期限利差 10Y-2Y 20日（bp）",
        "volume": "沪深300 量能（20日/120日）",
    }
    lines = [f"# A股宏观 Regime（{date_str}）", ""]
    if gate:
        lines += [f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）", ""]
    lines += [
        f"**{result['regime']}**（得分 {result['score']:+d}）—— {mm.advice(result['regime'])}",
        "",
        "| 因子 | +1 | -1 | 本次 |",
        "|---|---|---|---|",
    ]
    for key, label in labels.items():
        val = states.get(key, 0)
        mark = "+1" if val > 0 else "-1" if val < 0 else "0"
        lines.append(f"| {label} | 宽松/进攻 | 收紧/防守 | {mark} |")
    lines += ["", "> 合计 ≥3 → RISK_ON；≤-3 → RISK_OFF；其余 NEUTRAL。"]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股宏观 Regime（六因子投票）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--fixture-dir", help="离线模式：csi300/csi1000/chinext/yields CSV")
    parser.add_argument("--gate-file", default=str(GATE_STATE_FILE))
    parser.add_argument("--no-gate", action="store_true")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    if args.fixture_dir:
        fix = Path(args.fixture_dir)

        def _read(name):
            p = fix / name
            return pd.read_csv(p) if p.exists() else None

        csi300 = _read("csi300.csv")
        if csi300 is None:
            print("错误: fixture 缺少 csi300.csv", file=sys.stderr)
            return 1
        csi300["date"] = pd.to_datetime(csi300["date"])
        csi1000 = _read("csi1000.csv")
        chinext = _read("chinext.csv")
        for df in (csi1000, chinext):
            if df is not None:
                df["date"] = pd.to_datetime(df["date"])
        yields = _read("yields.csv")
        if yields is not None:
            yields["日期"] = pd.to_datetime(yields["日期"])
    else:
        try:
            import akshare as ak
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-macro-regime/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        csi300 = _cached_fetch("csi300", lambda: _fetch_index(ak, SYMBOLS["csi300"]))
        csi1000 = _cached_fetch("csi1000", lambda: _fetch_index(ak, SYMBOLS["csi1000"]))
        chinext = _cached_fetch("chinext", lambda: _fetch_index(ak, SYMBOLS["chinext"]))
        yields = _cached_fetch("yields", lambda: _fetch_yields(ak))
        if csi300 is None or csi300.empty:
            print("错误: 沪深300 数据不可用", file=sys.stderr)
            return 1
        csi300["date"] = pd.to_datetime(csi300["date"])

    states = compute_states(csi300, csi1000, chinext, yields)
    result = mm.composite_regime(states)
    gate = None if args.no_gate else _load_json(Path(args.gate_file))

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(states, result, date_str, gate)
    (out_dir / f"ashare_macro_regime_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "gate": gate, **result}
    (out_dir / f"ashare_macro_regime_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_macro_regime_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
