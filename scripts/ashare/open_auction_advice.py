"""开盘竞价建议：持仓高开 → 开盘价的卖出决策（时间点 09:26~09:29）。

历史验证结论（上证36年/创业板/科创50/上证50 全样本）：
- 高开≥1%日：盘中最低点相对开盘平均 -1.6~-2.5%，下探≥1%概率 56~70%
- 盘中「+1% 限价卖」仅 29~55% 能成交，未成交吃收盘 → 期望为负（t=-1.2~-3.8）
- 高开≥2%日：收盘收跌概率 53~69%（上证50 达 69%，收盘均值 -0.90%）
→ 结论：持仓遇高开 ≥1%，开盘价直接卖；盘中挂 +1% 限价单不划算。

本脚本在集合竞价结束后运行（09:26 起），读取：
- 持仓：--holdings-file（JSON 列表 [{symbol,name,cost,shares}]），缺省时从
  data/ashare/watchlist.json 中名字含「实仓」的条目解析（成本/股数写在名字里）
- 行情：腾讯实时接口（含今日开盘价）

输出：reports/ashare_open_advice_YYYYMMDD.{md,json}；恒退出 0。

用法：
    python3 scripts/ashare/open_auction_advice.py --output-dir reports/
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

INDEX_SYMBOLS = [("sh000001", "上证指数"), ("sz399006", "创业板指"), ("sh000688", "科创50")]

RULE_TEXT = (
    "规则（历史验证）：① 个股自身高开 ≥1% → 开盘价直接卖（全样本中位-0.20%缺口回吐，"
    "高开≥2%收跌概率53~69%）；不挂盘中+1%限价单——仅29~55%能冲过+1%。"
    "② 个股未高开但指数高开≥1% → 不卖在开盘：顺风日平开个股收盘vs开盘中位+0.45%"
    "（收跌概率40% vs 基线50%），倾向尾盘再评估（样本仅3个事件日，方向性证据）。"
)


def parse_quote(lines: list[str]) -> dict[str, dict]:
    """解析腾讯行情行 → {symbol: {name,price,prev_close,open,high,low,chg}}。"""
    out: dict[str, dict] = {}
    for raw in lines:
        if "~" not in raw:
            continue
        try:
            head, payload = raw.split('="', 1)
            symbol = head.split("_")[-1].strip()
            fields = payload.rstrip('";').split("~")
            out[symbol] = {
                "name": fields[1],
                "code": fields[2],
                "price": float(fields[3]),
                "prev_close": float(fields[4]),
                "open": float(fields[5]),
                "high": float(fields[33]),
                "low": float(fields[34]),
                "chg": float(fields[32]),
            }
        except (ValueError, IndexError):
            continue
    return out


def fetch_quotes(symbols: list[str]) -> dict[str, dict]:
    if not symbols:
        return {}
    url = "https://qt.gtimg.cn/q=" + ",".join(symbols)
    raw = urllib.request.urlopen(url, timeout=15).read().decode("gbk", "replace")
    return parse_quote(raw.strip().split(";"))


def gap_pct(q: dict, return_flag: bool = False):
    """开盘缺口（%）。集合竞价未定型（open=0）时用现价代理。"""
    prev = q["prev_close"]
    if prev <= 0:
        return (0.0, False) if return_flag else 0.0
    settled = q.get("open", 0.0) > 0
    base = q["open"] if settled else q["price"]
    gap = (base / prev - 1) * 100
    return (round(gap, 2), settled) if return_flag else round(gap, 2)


def decide(gap: float, market_gap_up: bool = False) -> tuple[str, str]:
    """缺口 → (级别, 建议)。market_gap_up=True 表示指数高开≥1%的顺风日。"""
    if gap >= 2.0:
        return "SELL_STRONG", "高开≥2%：开盘价直接卖（历史收跌概率53~69%，无条件执行）"
    if gap >= 1.0:
        return "SELL", "高开≥1%：开盘价直接卖（盘中平均下探1.6~2.5%，别等冲高）"
    if gap >= 0.5:
        return "WATCH", "高开0.5~1%：未达触发线，观察不卖；若盘中冲+1%可按计划减仓"
    if market_gap_up:
        return "HOLD_TAILWIND", (
            "个股未高开但指数高开≥1%：不卖在开盘——顺风日平开个股倾向尾盘漂移"
            "（收盘vs开盘中位+0.45%），等尾盘/次日按原规则评估"
        )
    return "HOLD", "未高开（<0.5%）：不触发开盘卖，按原持仓规则执行"


_NUM_RE = re.compile(r"成本\s*([0-9.]+)")
_SHARES_RE = re.compile(r"([0-9]+)\s*股")


def load_holdings(watchlist_path: Path, holdings_file: Path | None) -> tuple[list[dict], str]:
    """读持仓。优先 holdings JSON；否则从 watchlist 名字含「实仓」的条目解析。"""
    if holdings_file and holdings_file.exists():
        data = json.loads(holdings_file.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("holdings", [])
        return [dict(h) for h in data], "holdings-file"
    holdings: list[dict] = []
    if watchlist_path.exists():
        wl = json.loads(watchlist_path.read_text(encoding="utf-8"))
        for item in wl.get("watchlist", []):
            name = item.get("name", "")
            if "实仓" not in name:
                continue
            cost_m = _NUM_RE.search(name)
            shares_m = _SHARES_RE.search(name)
            holdings.append(
                {
                    "symbol": item["symbol"],
                    "name": name.split("(")[0],
                    "cost": float(cost_m.group(1)) if cost_m else None,
                    "shares": int(shares_m.group(1)) if shares_m else None,
                }
            )
    return holdings, "watchlist"


def render_markdown(holdings: list[dict], indices: list[dict], date_str: str) -> str:
    lines = [
        f"# 开盘竞价建议（{date_str}）",
        "",
        f"> {RULE_TEXT}",
        "",
        "## 市场开盘缺口",
        "",
        "| 指数 | 今开缺口 | 现价涨跌 |",
        "|---|---|---|",
    ]
    for ix in indices:
        lines.append(f"| {ix['name']} | {ix['gap']:+.2f}% | {ix['chg']:+.2f}% |")
    lines += ["", "## 持仓决策", ""]
    if not holdings:
        lines += ["无持仓记录（watchlist 里没有「实仓」条目，或未提供 holdings 文件）。", ""]
        return "\n".join(lines) + "\n"
    icon = {"SELL_STRONG": "🟥", "SELL": "🔴", "WATCH": "🟡", "HOLD_TAILWIND": "🟢", "HOLD": "⚪"}
    lines += [
        "| 标的 | 成本 | 昨收 | 今开 | 缺口 | 现价 | 浮动 | 判定 | 建议 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for h in holdings:
        cost = f"{h['cost']:.3f}" if h.get("cost") else "—"
        pnl = f"{(h['price'] / h['cost'] - 1) * 100:+.2f}%" if h.get("cost") else "—"
        open_s = f"{h['open']:.2f}" if h["open"] > 0 else "竞价中"
        settled_note = "" if h.get("settled", True) else "（竞价未定型，用现价代理）"
        lines.append(
            f"| {h['name']}({h['symbol'][2:]}) | {cost} | {h['prev_close']:.2f} | {open_s} "
            f"| {h['gap']:+.2f}% | {h['price']:.2f} | {pnl} | "
            f"{icon[h['level']]} {h['level']} | {h['advice']}{settled_note} |"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="开盘竞价卖出建议")
    parser.add_argument("--output-dir", default=str(_REPO_ROOT / "reports"))
    parser.add_argument(
        "--watchlist", default=str(_REPO_ROOT / "data" / "ashare" / "watchlist.json")
    )
    parser.add_argument("--holdings-file", default=str(_REPO_ROOT / "data" / "ashare" / "holdings.json"))
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    holdings, source = load_holdings(Path(args.watchlist), Path(args.holdings_file))
    symbols = [h["symbol"] for h in holdings] + [s for s, _ in INDEX_SYMBOLS]
    try:
        quotes = fetch_quotes(symbols)
    except Exception as exc:  # noqa: BLE001 - 网络失败不阻断
        print(f"警告: 行情获取失败（{str(exc)[:60]}），竞价建议跳过", file=sys.stderr)
        return 0

    indices = []
    for sym, name in INDEX_SYMBOLS:
        q = quotes.get(sym)
        if not q:
            continue
        g, _ = gap_pct(q, return_flag=True)
        indices.append({"name": name, "gap": g, "chg": q["chg"]})

    rows: list[dict] = []
    market_gap_up = any(ix["gap"] >= 1.0 for ix in indices)
    for h in holdings:
        q = quotes.get(h["symbol"])
        if not q:
            rows.append({**h, "price": 0, "prev_close": 0, "open": 0, "gap": 0,
                         "settled": False, "level": "HOLD", "advice": "行情缺失，按原规则执行"})
            continue
        gap, settled = gap_pct(q, return_flag=True)
        level, advice = decide(gap, market_gap_up=market_gap_up)
        rows.append(
            {
                **h,
                "price": q["price"],
                "prev_close": q["prev_close"],
                "open": q["open"],
                "gap": gap,
                "settled": settled,
                "level": level,
                "advice": advice,
            }
        )

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(rows, indices, date_str)
    (out_dir / f"ashare_open_advice_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_open_advice_{date_str}.json").write_text(
        json.dumps(
            {"date": date_str, "source": source, "indices": indices, "holdings": rows},
            ensure_ascii=False, indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_open_advice_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())