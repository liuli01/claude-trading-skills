"""A股盘前外盘信号 CLI：美股隔夜 + 日韩台早盘 → 合成外盘情绪。

用法：
    python3 skills/ashare-global-signal/scripts/global_signal.py --output-dir reports/
    python3 skills/ashare-global-signal/scripts/global_signal.py \
        --fixture-dir <dir> --output-dir <dir>

数据源：新浪财经 index_global_hist_sina（日韩台，中文键）+ index_us_stock_sina（美股三大指数）。
输出：reports/ashare_global_signal_YYYYMMDD.{md,json}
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
import global_math as gm

_REPO_ROOT = Path(__file__).resolve().parents[3]
CACHE_DIR = _REPO_ROOT / "data" / "ashare" / "global_bars"
CACHE_TTL_SECONDS = 3600  # 盘中快照每小时刷新；美股收盘数据日更

# (fixture 文件名, 显示名, 分组, sina 接口键/代码)
_US = [
    {"file": "DJI", "name": "道指", "group": "us", "key": ".DJI"},
    {"file": "SPX", "name": "标普500", "group": "us", "key": ".INX"},
    {"file": "IXIC", "name": "纳指", "group": "us", "key": ".IXIC"},
]
_ASIA = [
    {"file": "NKY", "name": "日经225", "group": "asia", "key": "日经225指数"},
    {"file": "KOSPI", "name": "首尔综合", "group": "asia", "key": "首尔综合指数"},
    {"file": "TWJQ", "name": "台湾加权", "group": "asia", "key": "中国台湾加权指数"},
]
_ALL = _US + _ASIA


def _load_fixture(fixture_dir: Path) -> dict[str, dict]:
    """离线模式：从 fixture 目录读 <file>.csv（date,close），返回 {file: {name,last,prev}}。"""
    out: dict[str, dict] = {}
    for item in _ALL:
        path = fixture_dir / f"{item['file']}.csv"
        if not path.exists():
            continue
        try:
            df = pd.read_csv(path)
            df["date"] = pd.to_datetime(df["date"])
            df = df.sort_values("date")
            closes = df["close"].to_numpy(float)
            if len(closes) < 2:
                continue
            out[item["file"]] = {
                "name": item["name"],
                "group": item["group"],
                "prev": float(closes[-2]),
                "last": float(closes[-1]),
                "date": str(df["date"].iloc[-1].date()),
            }
        except Exception:
            continue
    return out


def _load_live() -> dict[str, dict]:
    """在线模式：akshare 新浪接口拉美股 + 日韩台历史。"""
    try:
        import akshare as ak
    except ImportError:
        print(
            "错误: 缺少依赖 akshare。安装: pip install -r "
            "skills/ashare-global-signal/requirements.txt",
            file=sys.stderr,
        )
        sys.exit(2)
    out: dict[str, dict] = {}
    for item in _US:
        try:
            df = ak.index_us_stock_sina(symbol=item["key"])
            closes = df["close"].to_numpy(float)
            if len(closes) >= 2:
                out[item["file"]] = {
                    "name": item["name"],
                    "group": item["group"],
                    "prev": float(closes[-2]),
                    "last": float(closes[-1]),
                    "date": str(df["date"].iloc[-1]),
                }
        except Exception:
            continue
    for item in _ASIA:
        try:
            df = ak.index_global_hist_sina(symbol=item["key"])
            closes = df["close"].to_numpy(float)
            if len(closes) >= 2:
                out[item["file"]] = {
                    "name": item["name"],
                    "group": item["group"],
                    "prev": float(closes[-2]),
                    "last": float(closes[-1]),
                    "date": str(df["date"].iloc[-1]),
                }
        except Exception:
            continue
    return out


def _build_rows(data: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    us, asia = [], []
    # 亚太组里，date 落后于该组最新日期的指数视为数据滞后（stale）
    asia_dates = [
        str(d["date"]) for d in data.values() if d["group"] == "asia" and d.get("date")
    ]
    latest_asia = max(asia_dates) if asia_dates else None
    for item in _ALL:
        d = data.get(item["file"])
        if d is None:
            continue
        pct = gm.pct_change(d["prev"], d["last"])
        row = {
            "symbol": item["key"],
            "name": d["name"],
            "pct": round(pct, 2) if pct is not None else None,
            "last": round(d["last"], 2),
            "date": d["date"],
        }
        if d["group"] == "asia":
            if latest_asia and str(d.get("date")) < latest_asia:
                row["stale"] = True
            asia.append(row)
        else:
            us.append(row)
    return us, asia


def _signal_emoji(signal: str) -> str:
    return {
        "RISK_ON": "🟢",
        "SOFT_OFF": "🟡",
        "RISK_OFF": "🟠",
        "NEUTRAL": "⚪",
        "SOFT": "🟡",
        "PANIC": "🔴",
        "SELL_BIAS": "🔴",
        "CAUTIOUS": "🟠",
    }.get(signal, "⚪")


def render_markdown(us_rows, asia_rows, us_sig, asia_sig, syn, date_str: str) -> str:
    lines = [f"# A股盘前外盘信号（{date_str}）", ""]
    lines.append(
        f"> 合成信号：**{_signal_emoji(syn['signal'])} {syn['signal']}**"
        f"（美股 {us_sig['signal']} / 亚太 {asia_sig['signal']}）"
    )
    lines += ["", "## 美股隔夜", ""]
    lines += ["| 指数 | 收盘 | 涨跌 |", "|---|---|---|"]
    for r in us_rows:
        pct = f"{r['pct']:+.2f}%" if r["pct"] is not None else "—"
        lines.append(f"| {r['name']} | {r['last']} | {pct} |")
    lines += ["", "## 亚太早盘（先于 A股）", ""]
    lines += ["| 指数 | 最新 | 涨跌 |", "|---|---|---|"]
    for r in asia_rows:
        pct = f"{r['pct']:+.2f}%" if r["pct"] is not None else "—"
        name = r["name"] + ("（数据滞后）" if r.get("stale") else "")
        lines.append(f"| {name} | {r['last']} | {pct} |")
    lines += [
        "",
        "> 数据源：新浪财经（免费无 key）。东财 EM 全球指数接口拒连，不依赖。",
        "> 外盘只是背景板：真正的开仓决策仍看 A股自身闸门/FTD，不看外盘涨跌。",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股盘前外盘信号（美股隔夜 + 日韩台早盘）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--fixture-dir", help="离线模式：读 <file>.csv（date,close）")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    if args.fixture_dir:
        data = _load_fixture(Path(args.fixture_dir))
    else:
        data = _load_live()

    us_rows, asia_rows = _build_rows(data)
    if not us_rows and not asia_rows:
        print("错误: 没有可用的外盘数据", file=sys.stderr)
        return 1

    us_sig = gm.us_overnight(us_rows) if us_rows else {"signal": "NEUTRAL", "worst": None}
    asia_sig = gm.asia_morning(asia_rows) if asia_rows else {"signal": "NEUTRAL", "worst": None}
    syn = gm.synthesize(us_sig, asia_sig)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(us_rows, asia_rows, us_sig, asia_sig, syn, date_str)
    (out_dir / f"ashare_global_signal_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "us": us_sig,
        "asia": asia_sig,
        "synthesized": syn,
        "us_rows": us_rows,
        "asia_rows": asia_rows,
    }
    (out_dir / f"ashare_global_signal_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_global_signal_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
