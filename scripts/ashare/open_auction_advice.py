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

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[2]

INDEX_SYMBOLS = [("sh000001", "上证指数"), ("sz399006", "创业板指"), ("sh000688", "科创50")]

RULE_TEXT = (
    "规则（历史验证）：① 个股自身高开 ≥1% → 开盘价直接卖（全样本中位-0.20%缺口回吐，"
    "高开≥2%收跌概率53~69%）；不挂盘中+1%限价单——仅29~55%能冲过+1%。"
    "② 个股未高开但指数高开≥1% → 不卖在开盘：顺风日平开个股收盘vs开盘中位+0.45%"
    "（收跌概率40% vs 基线50%），倾向尾盘再评估（样本仅3个事件日，方向性证据）。"
)

GAP_PLAYBOOK_RULE = (
    "缺口决策卡（全历史验证）：高开时——科创50 永不追（高走概率45%/近低37%）；"
    "距30日低≤5% 不追开盘等回落；脱离低点(>5%)且前日放量≥1.5 → 开盘价买、次日收盘卖"
    "（期望+2.0~2.9%）。低开时——-1~-2% 小低开（上证50 +1%止盈观察级）；"
    "≤-2% 大低开不接（跌穿-4%概率70%，等盘中企稳）；盘中触-3~-3.8% 且未破-4% "
    "属个人规则有效区间（科创50/创业板）。"
)


def gap_playbook(gap: float, dist_low30: float | None, vol_ratio_prev: float | None,
                 is_kc50: bool) -> dict:
    """开盘缺口 → 行动卡。规则来自 2026-12-14 高开/低开全历史验证。"""
    if gap >= 0.5:
        if is_kc50:
            return {
                "action": "AVOID_CHASE",
                "advice": "科创50 高开永不追（历史高走概率仅45%，近30日低点附近37%）",
            }
        if dist_low30 is not None and dist_low30 <= 5:
            return {
                "action": "WAIT_PULLBACK",
                "advice": "高开但贴近30日低点：不追开盘，等回落（高走概率47~54%）",
            }
        if vol_ratio_prev is not None and vol_ratio_prev >= 1.2:
            return {
                "action": "OPEN_BUY",
                "advice": "高开+脱离低点+前日量能处于高阶段(≥30日均1.2倍)："
                "开盘价买、次日收盘卖（创业板60%/科创50 59%，均值+0.5~0.75%）",
            }
        return {"action": "WATCH", "advice": "高开但前日量能不足（<30日均1.2倍）：观察不买"}
    if gap >= -2.0 and gap <= -1.0:
        return {
            "action": "SMALL_GAP_DOWN",
            "advice": "小低开(-1~-2%)：上证50 低开+1%止盈观察级（训练段集中，非全时段有效）",
        }
    if gap < -2.0:
        return {
            "action": "SKIP_BIG_GAP",
            "advice": "大低开(≤-2%)：不接（跌穿-4%概率70%）；等盘中企稳后再评估",
        }
    return {"action": "NONE", "advice": "平开（-1%~+0.5%）：无缺口信号"}


def index_context(bars) -> dict:
    """从指数日线（截至前一日）计算距30日低点与前一日量比。"""
    if bars is None or len(bars) < 25:
        return {"dist_low30": None, "vol_ratio_prev": None}
    low30 = float(bars["low"].astype(float).tail(30).min())
    last_close = float(bars["close"].astype(float).iloc[-1])
    vol_col = "amount" if "amount" in bars.columns else "volume"
    v = bars[vol_col].astype(float)
    vol_ratio_prev = float(v.iloc[-1] / v.iloc[-31:-1].mean()) if v.iloc[-31:-1].mean() else None
    low120 = float(bars["low"].astype(float).tail(120).min()) if len(bars) >= 60 else None
    return {
        "dist_low30": round((last_close / low30 - 1) * 100, 2) if low30 > 0 else None,
        "dist_low120": round((last_close / low120 - 1) * 100, 2) if low120 else None,
        "vol_ratio_prev": round(vol_ratio_prev, 2) if vol_ratio_prev is not None else None,
    }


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


PROXY_URL = "https://hq.sinajs.cn/list=hf_CHA50CFD,gb_yinn,gb_yang"
YINN_BUCKETS = [
    (2.0, None, "YINN夜盘≥+2%：A股次日高开34%/平均缺口+0.15%/全日胜率58%"),
    (0.5, 2.0, "YINN夜盘+0.5~2%：高开17%/缺口0.00%/全日胜率57%"),
    (-0.5, 0.5, "YINN夜盘±0.5%：高开15%/缺口-0.02%/全日胜率54%"),
    (-2.0, -0.5, "YINN夜盘-0.5~-2%：高开11%/缺口-0.11%/全日胜率51%"),
    (-4.0, -2.0, "YINN夜盘-2~-4%：高开7%/缺口-0.37%/全日胜率45%"),
    (None, -4.0, "YINN夜盘≤-4%：高开5%/缺口-0.54%/全日胜率42%"),
]


def parse_proxy(lines: list[str]) -> dict:
    """解析新浪外盘：A50期货(hf_CHA50CFD)、YINN、YANG。"""
    out = {"a50_pct": None, "yinn_pct": None, "yang_pct": None}
    for raw in lines:
        if "=" not in raw:
            continue
        head, payload = raw.split("=", 1)
        fields = payload.strip().strip('";').split(",")
        if "CHA50CFD" in head:
            try:
                price, prev = float(fields[0]), float(fields[8])
                if prev > 0:
                    out["a50_pct"] = round((price / prev - 1) * 100, 2)
            except (ValueError, IndexError):
                pass
        elif "gb_yinn" in head:
            try:
                out["yinn_pct"] = float(fields[2])
            except (ValueError, IndexError):
                pass
        elif "gb_yang" in head:
            try:
                out["yang_pct"] = float(fields[2])
            except (ValueError, IndexError):
                pass
    return out


def fetch_proxies() -> dict:
    req = urllib.request.Request(PROXY_URL, headers={"Referer": "https://finance.sina.com.cn"})
    raw = urllib.request.urlopen(req, timeout=10).read().decode("gbk", "replace")
    out = parse_proxy(raw.strip().split(";"))
    out["nasdaq_pct"] = fetch_nasdaq_overnight()
    return out


def fetch_nasdaq_overnight() -> float | None:
    """纳指最近一个交易日涨跌（用于行业拖累预估）。"""
    try:
        import akshare as ak

        df = ak.index_us_stock_sina(symbol=".IXIC")[["date", "close"]].tail(3)
        closes = df["close"].astype(float).tolist()
        if len(closes) >= 2 and closes[-2]:
            return round((closes[-1] / closes[-2] - 1) * 100, 2)
    except Exception:  # noqa: BLE001
        return None
    return None


def proxy_expectation(yinn_pct: float | None) -> str:
    if yinn_pct is None:
        return "YINN 数据缺失"
    for lo, hi, text in YINN_BUCKETS:
        if (lo is None or yinn_pct >= lo) and (hi is None or yinn_pct < hi):
            return text
    return ""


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


def load_pending_orders(reports_dir: Path, today: pd.Timestamp, lookback_days: int = 15) -> list[dict]:
    """扫描近期计划 JSON，列出仍在有效期内的 buy-stop 挂单（勿撤清单）。"""
    out: list[dict] = []
    for f in sorted(reports_dir.glob("ashare_breakout_plans_*.json")):
        try:
            payload = json.loads(f.read_text(encoding="utf-8"))
            plan_date = pd.Timestamp(datetime.strptime(str(payload["date"]), "%Y%m%d"))
        except (ValueError, KeyError, json.JSONDecodeError):
            continue
        if (today - plan_date).days > lookback_days:
            continue
        for p in payload.get("plans", []):
            valid = int(p.get("valid_days") or 10)
            expiry = plan_date + pd.offsets.BDay(valid)
            left = len(pd.bdate_range(today, expiry)) - 1 if expiry > today else 0
            if left <= 0:
                continue
            out.append(
                {
                    "plan_date": str(plan_date.date()),
                    "code": p["code"],
                    "name": p["name"],
                    "entry": p["entry"],
                    "left": max(left, 0),
                    "actionable": p.get("actionable"),
                }
            )
    return out


def render_markdown(holdings: list[dict], indices: list[dict], date_str: str, proxies: dict | None = None, pending: list[dict] | None = None) -> str:
    lines = [
        f"# 开盘竞价建议（{date_str}）",
        "",
        f"> {RULE_TEXT}",
        "",
        "## 市场开盘缺口与决策卡",
        "",
        f"> {GAP_PLAYBOOK_RULE}",
        "",
        "| 指数 | 今开缺口 | 距30日低点 | 距120日低点 | 前日量比 | 决策 |",
        "|---|---|---|---|---|---|",
    ]
    action_icon = {
        "AVOID_CHASE": "🚫",
        "WAIT_PULLBACK": "⏳",
        "OPEN_BUY": "🟢",
        "WATCH": "👀",
        "SMALL_GAP_DOWN": "🟡",
        "SKIP_BIG_GAP": "🚫",
        "NONE": "⚪",
    }
    for ix in indices:
        d30 = ix.get("dist_low30")
        vr = ix.get("vol_ratio_prev")
        act = ix.get("action", "NONE")
        d120 = ix.get("dist_low120")
        lines.append(
            f"| {ix['name']} | {ix['gap']:+.2f}% | "
            f"{'—' if d30 is None else f'{d30:+.1f}%'} | "
            f"{'—' if d120 is None else f'{d120:+.1f}%'} | "
            f"{'—' if vr is None else f'{vr:.2f}'} | "
            f"{action_icon.get(act, '')} {act} |"
        )
    if proxies:
        lines += [
            "",
            "## 外盘中国资产（隔夜外资情绪）",
            "",
            f"- **A50期货夜盘**：{proxies.get('a50_pct') if proxies.get('a50_pct') is not None else '—'}%"
            f"｜**YINN（3倍做多）**：{proxies.get('yinn_pct')}%"
            f"｜**YANG（3倍做空）**：{proxies.get('yang_pct')}%",
            f"- 映射（2009-2026 回测）：{proxy_expectation(proxies.get('yinn_pct'))}",
        ]
        if proxies.get("nasdaq_pct") is not None:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import industry_tag as itag

            d = itag.industry_drag(proxies["nasdaq_pct"])
            lines.append(
                f"- 纳指昨夜 {proxies['nasdaq_pct']:+.2f}% → 今日行业拖累预估："
                f"医药 {d['医药']:+.2f}%｜半导体 {d['半导体']:+.2f}%｜其他 {d['其他']:+.2f}%"
                "（半导体最敏感、医药最防御；SELL_BIAS 日半导体计划作废、其他风险减半）"
            )
    lines += [""]
    for ix in indices:
        if ix.get("advice"):
            lines.append(f"- **{ix['name']}**：{ix['advice']}")
    if pending:
        lines += ["", "## 有效挂单清单（勿撤）", "", "| 计划日 | 代码 | 名称 | 挂单价 | 剩余有效期(交易日) | 状态 |",
                  "|---|---|---|---|---|---|"]
        for p in pending:
            st = "可执行" if p.get("actionable") else ("观望" if p.get("actionable") is False else "外盘未知")
            lines.append(f"| {p['plan_date']} | {p['code']} | {p['name']} | {p['entry']} | {p['left']} | {st} |")
        lines += ["", "> 挂单在有效期内不要撤——未触发只是市场没给机会；撤单前检查：买点是否被跌破？外盘是否已变？", ""]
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
        ctx = {"dist_low30": None, "vol_ratio_prev": None}
        bars_path = _REPO_ROOT / "data" / "ashare" / "index_bars" / f"{sym}.csv"
        if bars_path.exists():
            try:
                bars = pd.read_csv(bars_path, parse_dates=["date"]).sort_values("date")
                ctx = index_context(bars)
            except (ValueError, KeyError, OSError):
                pass
        pb = gap_playbook(g, ctx["dist_low30"], ctx["vol_ratio_prev"], is_kc50=(sym == "sh000688"))
        d120 = ctx.get("dist_low120")
        if sym in ("sh000688", "sz399006") and d120 is not None and 5 <= d120 <= 20:
            pb["advice"] += (
                f"｜距120日低 {d120:.1f}%：若盘中触-3%不要盘中接——"
                "等尾盘确认「收盘创10日新低」再买（科创50可执行版23次/96%/+1.46%，"
                "近期8次+0.46%；创业板该形态为负勿用）；+2%止盈、10日时限、仓位≤10%"
            )
        indices.append({"name": name, "gap": g, "chg": q["chg"], **ctx, **pb})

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

    proxies = None
    try:
        proxies = fetch_proxies()
    except Exception as exc:  # noqa: BLE001
        print(f"警告: 外盘中国资产获取失败（{str(exc)[:50]}）", file=sys.stderr)
    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pending = load_pending_orders(_REPO_ROOT / "reports", pd.Timestamp.now().normalize())
    md = render_markdown(rows, indices, date_str, proxies, pending)
    (out_dir / f"ashare_open_advice_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_open_advice_{date_str}.json").write_text(
        json.dumps(
            {"date": date_str, "source": source, "indices": indices, "holdings": rows, "proxies": proxies},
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