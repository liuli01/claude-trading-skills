#!/usr/bin/env python3
"""盯盘哨兵：拉实时行情，对照触发规则，只在状态变化时输出警报。

监控名单从 data/ashare/watchlist.json 读取（可用 --watchlist 指定其他路径），
改候选/持仓不必改动源码。每次运行输出一行状态摘要；触发规则从"未触发"变为
"已触发"时输出 ALERT 行。状态存 data/ashare/watch_state.json（同日去重，换日
自动重置）。非交易时段（9:25-11:30 / 13:00-15:05 之外）输出 IDLE 并退出。

监控名单格式见 scripts/ashare/watchlist.example.json：
    {"watchlist": [{"symbol": "sz002708", "name": "光洋股份",
                    "rules": [["above", 30.97, "买点触发", 1.5],
                              ["below", 29.42, "止损触发"]]}]}
规则方向：above=价格上穿、below=价格跌破、below_pct=涨跌幅低于阈值（指数熔断）；
第四项可选，为 above 买点要求的最小量比（默认 0，不要求）。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/
import a_share_quote as tq
from proxy_pool import get_proxy_pool, run_with_proxy_retry

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data" / "ashare"
STATE_FILE = DATA_DIR / "watch_state.json"
GATE_FILE = DATA_DIR / "market_gate.json"
WATCHLIST_FILE = DATA_DIR / "watchlist.json"

DIRECTIONS = ("above", "below", "below_pct")


class WatchlistError(ValueError):
    """监控名单配置错误。"""


def load_watchlist(path: Path) -> dict[str, dict]:
    """读取并校验监控名单，返回 {symbol: {"name": str, "rules": [(方向, 价位, 文案, 量比)]}}。"""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise WatchlistError(
            f"监控名单文件不存在: {path}（可复制 scripts/ashare/watchlist.example.json）"
        ) from None
    except (OSError, json.JSONDecodeError) as exc:
        raise WatchlistError(f"读取监控名单失败: {path}: {exc}") from exc

    items = raw.get("watchlist") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        raise WatchlistError(f"监控名单格式错误: {path} 顶层需为 {{'watchlist': [...]}}")
    if not items:
        raise WatchlistError(f"监控名单为空: {path}")

    watchlist: dict[str, dict] = {}
    for item in items:
        symbol = item.get("symbol") if isinstance(item, dict) else None
        if not symbol:
            raise WatchlistError(f"监控名单条目缺少 symbol: {item}")
        if symbol in watchlist:
            raise WatchlistError(f"监控名单 symbol 重复: {symbol}")
        rules = []
        for rule in item.get("rules", []):
            if not isinstance(rule, (list, tuple)) or len(rule) not in (3, 4):
                raise WatchlistError(
                    f"{symbol} 规则格式错误（需 [方向, 价位, 文案] 或再加量比）: {rule}"
                )
            direction, level, message = rule[0], rule[1], rule[2]
            min_vol_ratio = rule[3] if len(rule) == 4 else 0.0
            if direction not in DIRECTIONS:
                raise WatchlistError(f"{symbol} 规则方向必须是 {DIRECTIONS}: {direction}")
            if not isinstance(level, (int, float)) or isinstance(level, bool):
                raise WatchlistError(f"{symbol} 规则价位必须是数值: {level}")
            rules.append((direction, level, message, float(min_vol_ratio)))
        watchlist[symbol] = {"name": item.get("name", symbol), "rules": rules}
    return watchlist


def fetch_quotes(symbols: list[str]) -> list[dict]:
    """拉取腾讯实时行情快照；限流时自动换代理重试一次。"""
    url = tq.TENCENT_QUOTE_URL.format(symbols=",".join(symbols))

    def call(proxy):
        text = tq.http_get(url, 10, proxy=proxy).decode("gbk", errors="replace")
        quotes, _ = tq.parse_tencent_response(text)
        return quotes

    return run_with_proxy_retry(call, get_proxy_pool())


def evaluate(
    quotes: list[dict], watchlist: dict[str, dict], fired: set[str], now: datetime | None = None
) -> tuple[list[str], set[str]]:
    """对照规则评估行情，返回（待输出行, 已触发集合）。不打印、不落盘。"""
    stamp = f" {now:%H:%M}" if now else ""
    fired = set(fired)
    lines: list[str] = []
    status_parts: list[str] = []
    for q in quotes:
        sym = q["symbol"]
        info = watchlist.get(sym)
        if info is None:
            continue
        price = q["price"]
        pct = q["change_pct"]
        vol_ratio = q.get("volume_ratio")
        vr_text = f" 量比{vol_ratio:.1f}" if vol_ratio else ""
        status_parts.append(f"{info['name']} {price:.2f} ({pct:+.2f}%{vr_text})")
        for direction, level, message, min_vol_ratio in info["rules"]:
            key = f"{sym}:{direction}:{level}"
            if direction == "below_pct":
                hit = pct < level
            elif direction == "below":
                hit = price < level
            else:  # above：价格上穿，且若要求量比则必须放量确认
                hit = price >= level
                if hit and min_vol_ratio and (vol_ratio or 0) < min_vol_ratio:
                    status_parts.append(
                        f"[{info['name']} 价格已破 {level} 但量比 {vol_ratio or 0:.1f}"
                        f"<{min_vol_ratio}，无量不追]"
                    )
                    continue
            if hit and key not in fired:
                fired.add(key)
                lines.append(f"ALERT{stamp} {message}（现价 {price:.2f}{vr_text}）")
    if status_parts:
        lines.append("OK " + " | ".join(status_parts))
    return lines, fired


def gate_change_alert(gate_file: Path, state: dict) -> str | None:
    """市场闸门等级变化时返回警报文本；首次记录/无变化/无数据返回 None。"""
    try:
        gate = json.loads(gate_file.read_text(encoding="utf-8"))
        level = gate["level"]
    except (OSError, json.JSONDecodeError, KeyError):
        return None
    prev = state.get("gate_level")
    state["gate_level"] = level
    if prev is None or prev == level:
        return None
    return f"🚨 市场闸门等级变化: {prev} → {level}（新仓上限 {gate.get('position_cap_pct')}%）"


def is_trading_time(now: datetime) -> bool:
    if now.weekday() >= 5:
        return False
    hm = now.hour * 60 + now.minute
    return (9 * 60 + 25) <= hm <= (11 * 60 + 30) or (13 * 60) <= hm <= (15 * 60 + 5)


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
        if state.get("date") == datetime.now().strftime("%Y%m%d"):
            return state
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["date"] = datetime.now().strftime("%Y%m%d")
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="盯盘哨兵：对照监控名单输出状态与触发警报")
    parser.add_argument(
        "--watchlist",
        type=Path,
        default=WATCHLIST_FILE,
        help=f"监控名单 JSON 路径（默认 {WATCHLIST_FILE}）",
    )
    args = parser.parse_args(argv)

    try:
        watchlist = load_watchlist(args.watchlist)
    except WatchlistError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 1

    now = datetime.now()
    if not is_trading_time(now):
        print(f"IDLE 非交易时段 {now:%H:%M}")
        return 0

    state = load_state()
    gate_msg = gate_change_alert(GATE_FILE, state)
    if gate_msg:
        print(f"ALERT {now:%H:%M} {gate_msg}")
    fired = set(state.get("fired", []))
    symbols = list(watchlist)
    try:
        quotes = fetch_quotes(symbols)
    except OSError as exc:
        print(f"WARN 行情获取失败: {exc}")
        return 0  # 网络失败不告警，下一轮再说

    lines, fired = evaluate(quotes, watchlist, fired, now)
    for line in lines:
        print(line)
    state["fired"] = sorted(fired)
    save_state(state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
