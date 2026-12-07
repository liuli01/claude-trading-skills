#!/usr/bin/env python3
"""Fetch real-time A-share quotes from Tencent's free public API (qt.gtimg.cn).

Data source: https://qt.gtimg.cn/q=sh600519,sz000001 (the same free endpoint
used by desktop tools like "摸鱼看盘"). No API key, no Referer required.
Response is GBK-encoded, tilde-delimited. Free L1 quotes update every ~3s;
polling faster than that is pointless.

Fallback: akshare (Eastmoney spot snapshot) when Tencent is unreachable.
akshare is an optional dependency: pip install akshare

Usage:
    python3 scripts/a_share_quote.py 600519 000001.SZ sh000001
    python3 scripts/a_share_quote.py sh600519 --stdout
    python3 scripts/a_share_quote.py 600519 --source akshare

Output: JSON report written to --output-dir (default reports/), filename
a_share_quotes_YYYYMMDD_HHMMSS.json, plus a summary table on stdout.

Exit codes: 0 success, 1 error, 2 missing optional dependency.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

TENCENT_QUOTE_URL = "https://qt.gtimg.cn/q={symbols}"
TENCENT_SOURCE = "tencent_qt_gtimg_cn"
AKSHARE_SOURCE = "akshare_eastmoney"
BATCH_SIZE = 50  # Tencent accepts large batches; stay conservative

# Field indices in the tilde-delimited Tencent record (v_sh600519="...").
# Pre-timestamp fields are at stable absolute positions; everything after the
# 14-digit timestamp shifts between record types (index records carry extra
# empty pairs), so post-timestamp fields are addressed relative to the
# timestamp position instead.
F_NAME = 1
F_CODE = 2
F_PRICE = 3
F_PREV_CLOSE = 4
F_OPEN = 5
F_VOLUME = 6  # 成交量（手）
F_BID1 = 9  # 买一价/量起，共5档，每档2个字段（指数记录此处全零，会被过滤）
F_ASK1 = 19  # 卖一价/量起，共5档

# Offsets relative to the timestamp field:
R_TIME = 0  # YYYYMMDDHHMMSS
R_CHANGE = 1
R_CHANGE_PCT = 2
R_HIGH = 3
R_LOW = 4
R_TURNOVER = 7  # 成交额（万）
R_TURNOVER_RATE = 8  # 换手率 %
R_PE_TTM = 9
R_AMPLITUDE = 13  # 振幅 %
R_FLOAT_MV = 14  # 流通市值（亿）
R_TOTAL_MV = 15  # 总市值（亿）
R_PB = 16
R_LIMIT_UP = 17  # 指数为 -1（无涨跌停）
R_LIMIT_DOWN = 18
R_VOLUME_RATIO = 19  # 量比
R_AVG_PRICE = 21  # 均价
R_TYPE_FLAG = 31  # "GP-A" 股票 / "ZS" 指数
R_HIGH_52W = 37
R_LOW_52W = 38

_TIMESTAMP_RE = re.compile(r"\d{14}")


def normalize_symbol(raw: str) -> str:
    """Normalize user input to Tencent format: sh600519 / sz000001 / bj430047."""
    s = raw.strip().lower()
    m = re.fullmatch(r"(\d{6})[._-]?(sh|sz|bj)?", s) or re.fullmatch(r"(sh|sz|bj)[._-]?(\d{6})", s)
    if not m:
        raise ValueError(f"无法识别的证券代码: {raw!r}（期望如 600519 / 000001.SZ / sh600519）")
    groups = [g for g in m.groups() if g]
    if groups[0].isdigit():
        code, market = groups[0], groups[1] if len(groups) > 1 else None
    else:
        market, code = groups[0], groups[1]
    if market is None:
        if code.startswith(("6", "9")):
            market = "sh"
        elif code.startswith(("0", "2", "3")):
            market = "sz"
        elif code.startswith(("4", "8")):
            market = "bj"
        else:
            raise ValueError(f"无法推断交易所: {raw!r}")
    return f"{market}{code}"


def chunked(seq: list, size: int):
    for i in range(0, len(seq), size):
        yield seq[i : i + size]


def _field(fields: list[str], i: int) -> str | None:
    try:
        v = fields[i].strip()
    except IndexError:
        return None
    return v or None


def _to_float(v: str | None) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def _to_int(v: str | None) -> int | None:
    if v is None:
        return None
    try:
        return int(float(v))
    except ValueError:
        return None


def _format_quote_time(raw: str | None) -> str | None:
    if raw and _TIMESTAMP_RE.fullmatch(raw):
        return f"{raw[0:4]}-{raw[4:6]}-{raw[6:8]}T{raw[8:10]}:{raw[10:12]}:{raw[12:14]}"
    return None


def _positive(value: float | None) -> float | None:
    """Tencent uses 0/-1 as N/A markers (e.g. 指数无涨跌停) — normalize to None."""
    return value if value and value > 0 else None


def _find_timestamp_index(fields: list[str]) -> int | None:
    for i in range(25, len(fields)):
        if _TIMESTAMP_RE.fullmatch(fields[i].strip()):
            return i
    return None


def _parse_depth(fields: list[str], start: int) -> list[list]:
    """Parse 5-level bid/ask depth starting at index start; drop empty/zero levels."""
    depth = []
    for level in range(5):
        price = _to_float(_field(fields, start + level * 2))
        vol = _to_int(_field(fields, start + level * 2 + 1))
        if price:
            depth.append([price, vol])
    return depth


def parse_quote(symbol: str, fields: list[str]) -> dict:
    if len(fields) < 10 or not _field(fields, F_NAME):
        raise ValueError("字段数不足，非有效行情记录")
    t = _find_timestamp_index(fields)
    if t is None:
        raise ValueError("记录中找不到行情时间戳")
    at = lambda rel: _field(fields, t + rel)  # noqa: E731
    prev_close = _to_float(_field(fields, F_PREV_CLOSE))
    change = _to_float(at(R_CHANGE))
    change_pct = _to_float(at(R_CHANGE_PCT))
    if change_pct is None and change is not None and prev_close:
        change_pct = round(change / prev_close * 100, 4)
    type_flag = at(R_TYPE_FLAG) or ""
    is_index = type_flag == "ZS" or bool(re.match(r"^(sh000|sz399|sh880)", symbol))
    return {
        "symbol": symbol,
        "code": _field(fields, F_CODE),
        "name": _field(fields, F_NAME),
        "is_index": is_index,
        "price": _to_float(_field(fields, F_PRICE)),
        "prev_close": prev_close,
        "open": _to_float(_field(fields, F_OPEN)),
        "high": _to_float(at(R_HIGH)),
        "low": _to_float(at(R_LOW)),
        "change": change,
        "change_pct": change_pct,
        "volume_lots": _to_int(_field(fields, F_VOLUME)),
        "turnover_wan": _to_float(at(R_TURNOVER)),
        "turnover_rate": _to_float(at(R_TURNOVER_RATE)),
        "amplitude_pct": _to_float(at(R_AMPLITUDE)),
        "pe_ttm": _to_float(at(R_PE_TTM)),
        "pb": _to_float(at(R_PB)),
        "float_mv_yi": _to_float(at(R_FLOAT_MV)),
        "total_mv_yi": _to_float(at(R_TOTAL_MV)),
        "limit_up": _positive(_to_float(at(R_LIMIT_UP))),
        "limit_down": _positive(_to_float(at(R_LIMIT_DOWN))),
        "volume_ratio": _to_float(at(R_VOLUME_RATIO)),
        "avg_price": _to_float(at(R_AVG_PRICE)),
        "high_52w": _to_float(at(R_HIGH_52W)),
        "low_52w": _to_float(at(R_LOW_52W)),
        "bids": _parse_depth(fields, F_BID1),
        "asks": _parse_depth(fields, F_ASK1),
        "quote_time": _format_quote_time(at(R_TIME)),
        "source": TENCENT_SOURCE,
    }


def parse_tencent_response(text: str) -> tuple[list[dict], list[str]]:
    """Parse multi-line v_XXX="..." response. Returns (quotes, errors)."""
    quotes: list[dict] = []
    errors: list[str] = []
    for m in re.finditer(r'v_(\w+)="([^"]*)";', text):
        symbol, payload = m.group(1), m.group(2)
        if symbol.startswith("pv_none"):  # 腾讯对无效代码的应答
            continue
        try:
            quotes.append(parse_quote(symbol, payload.split("~")))
        except ValueError as exc:
            errors.append(f"{symbol}: {exc}")
    return quotes, errors


def http_get(url: str, timeout: float, proxy: str | None = None) -> bytes:
    """GET 请求；proxy 非空时通过该代理（直连失败后的限流回退用）。"""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    if proxy:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
        with opener.open(req, timeout=timeout) as resp:
            return resp.read()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_tencent(symbols: list[str], timeout: float) -> tuple[list[dict], list[str]]:
    quotes: list[dict] = []
    errors: list[str] = []
    for batch in chunked(symbols, BATCH_SIZE):
        url = TENCENT_QUOTE_URL.format(symbols=",".join(batch))
        text = http_get(url, timeout).decode("gbk", errors="replace")
        q, e = parse_tencent_response(text)
        quotes.extend(q)
        errors.extend(e)
    return quotes, errors


def fetch_akshare(symbols: list[str], timeout: float) -> tuple[list[dict], list[str]]:
    """Fallback: Eastmoney full-spot snapshot via akshare (optional dependency)."""
    try:
        import akshare as ak  # noqa: PLC0415 - optional dependency, lazy import
    except ImportError as exc:
        raise RuntimeError("缺少可选依赖 akshare。安装: pip install akshare") from exc
    df = ak.stock_zh_a_spot_em()  # 全市场快照，一次请求
    wanted = {s[2:]: s for s in symbols if not re.match(r"^(sh000|sz399)", s)}
    df = df[df["代码"].astype(str).isin(wanted)]
    quotes = []
    for _, row in df.iterrows():
        code = str(row["代码"])
        quotes.append(
            {
                "symbol": wanted[code],
                "code": code,
                "name": str(row["名称"]),
                "is_index": False,
                "price": _to_float(str(row.get("最新价"))),
                "prev_close": _to_float(str(row.get("昨收"))),
                "open": _to_float(str(row.get("今开"))),
                "high": _to_float(str(row.get("最高"))),
                "low": _to_float(str(row.get("最低"))),
                "change": _to_float(str(row.get("涨跌额"))),
                "change_pct": _to_float(str(row.get("涨跌幅"))),
                "volume_lots": _to_int(str(row.get("成交量"))),
                "turnover_wan": (_to_float(str(row.get("成交额"))) or 0) / 1e4 or None,
                "turnover_rate": _to_float(str(row.get("换手率"))),
                "amplitude_pct": _to_float(str(row.get("振幅"))),
                "pe_ttm": _to_float(str(row.get("市盈率-动态"))),
                "pb": _to_float(str(row.get("市净率"))),
                "float_mv_yi": (_to_float(str(row.get("流通市值"))) or 0) / 1e8 or None,
                "total_mv_yi": (_to_float(str(row.get("总市值"))) or 0) / 1e8 or None,
                "limit_up": None,
                "limit_down": None,
                "volume_ratio": _to_float(str(row.get("量比"))),
                "avg_price": None,
                "high_52w": None,
                "low_52w": None,
                "bids": [],
                "asks": [],
                "quote_time": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                "source": AKSHARE_SOURCE,
            }
        )
    missing = [s for c, s in wanted.items() if c not in set(df["代码"].astype(str))]
    errors = [f"{s}: akshare 快照中未找到" for s in missing]
    return quotes, errors


def fetch_quotes(
    symbols: list[str], source: str = "auto", timeout: float = 10.0
) -> tuple[list[dict], list[str], str]:
    """Returns (quotes, errors, source_used)."""
    if source in ("auto", "tencent"):
        try:
            quotes, errors = fetch_tencent(symbols, timeout)
            return quotes, errors, TENCENT_SOURCE
        except (OSError, urllib.error.URLError) as exc:
            if source == "tencent":
                raise
            print(f"腾讯接口不可用（{exc}），切换到 akshare 兜底源...", file=sys.stderr)
    if source in ("auto", "akshare"):
        quotes, errors = fetch_akshare(symbols, timeout)
        return quotes, errors, AKSHARE_SOURCE
    raise ValueError(f"未知数据源: {source}")


def _print_summary(quotes: list[dict]) -> None:
    if not quotes:
        return
    print(f"{'代码':<10}{'名称':<12}{'最新价':>10}{'涨跌幅%':>9}{'成交额(万)':>14}")
    for q in quotes:
        pct = f"{q['change_pct']:+.2f}" if q["change_pct"] is not None else "-"
        price = f"{q['price']:.2f}" if q["price"] is not None else "-"
        amount = f"{q['turnover_wan']:,.0f}" if q["turnover_wan"] is not None else "-"
        print(f"{q['symbol']:<10}{str(q['name']):<12}{price:>10}{pct:>9}{amount:>14}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="A股实时行情抓取（腾讯 qt.gtimg.cn 免费接口，akshare 兜底）"
    )
    parser.add_argument("symbols", nargs="+", help="证券代码，如 600519 000001.SZ sh000001")
    parser.add_argument(
        "--source",
        choices=["auto", "tencent", "akshare"],
        default="auto",
        help="数据源（默认 auto：腾讯优先，失败自动切换 akshare）",
    )
    parser.add_argument("--timeout", type=float, default=10.0, help="网络超时秒数（默认 10）")
    parser.add_argument("--output-dir", default="reports", help="JSON 输出目录（默认 reports/）")
    parser.add_argument("--stdout", action="store_true", help="同时在 stdout 打印完整 JSON")
    args = parser.parse_args(argv)

    # Windows 控制台默认 GBK，保证中文输出不炸
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    symbols: list[str] = []
    for raw in args.symbols:
        try:
            symbols.append(normalize_symbol(raw))
        except ValueError as exc:
            print(f"错误: {exc}", file=sys.stderr)
            return 1

    try:
        quotes, errors, source_used = fetch_quotes(symbols, args.source, args.timeout)
    except RuntimeError as exc:  # akshare 缺失
        print(f"错误: {exc}", file=sys.stderr)
        return 2
    except (OSError, urllib.error.URLError, ValueError) as exc:
        print(f"错误: 行情获取失败: {exc}", file=sys.stderr)
        return 1

    for err in errors:
        print(f"警告: {err}", file=sys.stderr)

    report = {
        "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": source_used,
        "count": len(quotes),
        "quotes": quotes,
        "errors": errors,
    }
    payload = json.dumps(report, ensure_ascii=False, indent=2)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"a_share_quotes_{datetime.now():%Y%m%d_%H%M%S}.json"
    out_file.write_text(payload + "\n", encoding="utf-8")

    _print_summary(quotes)
    print(f"\n数据源: {source_used} | 已保存: {out_file}")
    if args.stdout:
        print(payload)
    return 0 if quotes else 1


if __name__ == "__main__":
    sys.exit(main())
