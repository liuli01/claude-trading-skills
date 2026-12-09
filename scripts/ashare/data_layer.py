"""A股数据层：股票名录、腾讯批量快照、akshare 日线缓存。

只负责数据获取与本地 CSV 缓存，不含任何筛选逻辑。
腾讯行情解析复用 scripts/a_share_quote.py。
"""

from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/
sys.path.insert(0, str(Path(__file__).resolve().parent))  # scripts/ashare
import a_share_quote as tq
from proxy_pool import env_proxy, get_proxy_pool, run_with_proxy_retry

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "ashare"
SNAPSHOT_DIR = CACHE_DIR / "snapshot"
BARS_DIR = CACHE_DIR / "bars"
UNIVERSE_FILE = CACHE_DIR / "universe.csv"

TRADABLE_PREFIXES = ("000", "001", "002", "003", "300", "301", "600", "601", "603", "605", "688")


def is_tradable_a_share(code: str) -> bool:
    """沪深 A 股白名单；排除北交所(4/8/920)、B股(900/200)、CDR(689)。"""
    return len(code) == 6 and code.isdigit() and code.startswith(TRADABLE_PREFIXES)


def symbol_of(code: str) -> str:
    if not is_tradable_a_share(code):
        raise ValueError(f"非沪深 A 股代码: {code!r}")
    return f"sh{code}" if code.startswith(("6",)) else f"sz{code}"


def _fetch_universe() -> pd.DataFrame:
    try:
        import akshare as ak
    except ImportError:
        print("错误: 缺少依赖 akshare。安装: pip install akshare", file=sys.stderr)
        sys.exit(2)
    df = ak.stock_info_a_code_name()
    df["code"] = df["code"].astype(str).str.zfill(6)
    df = df[df["code"].map(is_tradable_a_share)][["code", "name"]].reset_index(drop=True)
    return df


def get_universe(refresh: bool = False) -> pd.DataFrame:
    if not refresh and UNIVERSE_FILE.exists():
        return pd.read_csv(UNIVERSE_FILE, dtype={"code": str})
    df = _fetch_universe()
    df["symbol"] = df["code"].map(symbol_of)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(UNIVERSE_FILE, index=False, encoding="utf-8-sig")
    return df


def _fetch_snapshot(
    symbols: list[str], batch: int = 80, pause: float = 0.15, timeout: float = 10.0
) -> pd.DataFrame:
    """腾讯批量行情全市场快照。批间 sleep 防限流；限流时换代理重试。"""
    quotes: list[dict] = []
    pool = get_proxy_pool()
    for i in range(0, len(symbols), batch):
        part = symbols[i : i + batch]
        url = tq.TENCENT_QUOTE_URL.format(symbols=",".join(part))

        def call(proxy, url=url):
            return _retry_call(lambda: tq.http_get(url, timeout, proxy=proxy))

        try:
            text = run_with_proxy_retry(call, pool).decode("gbk", errors="replace")
            q, errors = tq.parse_tencent_response(text)
            quotes.extend(q)
            for e in errors:
                print(f"警告: {e}", file=sys.stderr)
        except OSError as exc:
            print(f"警告: 批次 {part[0]}..{part[-1]} 跳过（{exc}）", file=sys.stderr)
        time.sleep(pause)
    return pd.DataFrame(quotes)


def _is_preopen_snapshot(df: pd.DataFrame) -> bool:
    """盘前/休市快照：成交量列存在但全为 0（集合竞价前腾讯返回全零量）。
    此类快照落盘会毒化全天缓存（换手率/成交额全 0，粗筛清空），按无效处理。"""
    vol = df.get("volume_lots")
    if vol is None:
        return False
    return float(pd.to_numeric(vol, errors="coerce").fillna(0).sum()) <= 0


def get_snapshot(refresh: bool = False) -> pd.DataFrame:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    path = SNAPSHOT_DIR / f"snapshot_{datetime.now():%Y%m%d}.csv"
    if not refresh and path.exists():
        return pd.read_csv(path, dtype={"code": str})
    universe = get_universe()
    df = _fetch_snapshot(list(universe["symbol"]))
    # 全批次失败 / 盘前全零量时不写缓存，避免空文件或盘前快照毒化全天
    if not df.empty and not _is_preopen_snapshot(df):
        df.to_csv(path, index=False, encoding="utf-8-sig")
    return df


BAR_RENAME = {
    "日期": "date",
    "开盘": "open",
    "收盘": "close",
    "最高": "high",
    "最低": "low",
    "成交量": "volume_lots",
    "成交额": "amount",
    "振幅": "amplitude_pct",
    "涨跌幅": "change_pct",
    "换手率": "turnover_rate",
}
BAR_COLUMNS_EN = [
    "date",
    "open",
    "close",
    "high",
    "low",
    "volume_lots",
    "amount",
    "amplitude_pct",
    "change_pct",
    "turnover_rate",
]
# 磁盘缓存至少保留的行数：不同技能按各自窗口读取同一份缓存，
# 小窗口调用不得截断长历史（如 VCP 需要 220+，主题检测只需 160）。
CACHE_KEEP_ROWS = 400

# 东财熔断：连续失败达到阈值后，本进程内直接走腾讯源
EM_FAIL_LIMIT = 5
_em_fail_streak = 0
_em_disabled = False


def reset_em_breaker() -> None:
    """测试/长驻进程用：重置东财熔断状态。"""
    global _em_fail_streak, _em_disabled
    _em_fail_streak = 0
    _em_disabled = False


def _retry_call(fn, attempts: int = 3):
    """单个数据源请求的指数退避重试。"""
    for attempt in range(attempts):
        try:
            return fn()
        except Exception:
            if attempt == attempts - 1:
                raise
            time.sleep(2**attempt)


def _fetch_bars_em(ak, code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """东财源：指数退避重试 3 次；限流时换代理重试一次；仍失败抛异常。"""

    def call(proxy):
        def fetch():
            return ak.stock_zh_a_hist(
                symbol=code, period="daily", start_date=start_date, end_date=end_date, adjust="qfq"
            )

        if proxy:
            with env_proxy(proxy):
                return _retry_call(fetch)
        return _retry_call(fetch)

    df = run_with_proxy_retry(call, get_proxy_pool())
    df = df.rename(columns=BAR_RENAME)
    df["date"] = pd.to_datetime(df["date"])
    return df[BAR_COLUMNS_EN]


def _fetch_bars_tx(ak, code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """腾讯源：指数退避重试 3 次；限流时换代理重试一次。

    腾讯返回 amount 实为成交量（手）→ volume_lots；成交额/振幅/涨跌幅/换手率补 NaN。
    """
    symbol = symbol_of(code)

    def call(proxy):
        def fetch():
            return ak.stock_zh_a_hist_tx(
                symbol=symbol, start_date=start_date, end_date=end_date, adjust="qfq"
            )

        if proxy:
            with env_proxy(proxy):
                return _retry_call(fetch)
        return _retry_call(fetch)

    df = run_with_proxy_retry(call, get_proxy_pool())
    df = df.rename(columns={"amount": "volume_lots"})
    df["date"] = pd.to_datetime(df["date"])
    for col in BAR_COLUMNS_EN:  # 东财有而腾讯缺的列补 NaN，保证输出列恒定
        if col not in df.columns:
            df[col] = float("nan")
    return df[BAR_COLUMNS_EN]


def _fetch_bars(code: str, start_date: str, end_date: str, source: str = "auto") -> pd.DataFrame:
    """拉单票前复权日线。source: em=东财 / tx=腾讯 / auto=东财失败自动切腾讯。

    auto 模式下东财连续失败 EM_FAIL_LIMIT 次即熔断，本进程内后续直接走腾讯。
    """
    global _em_fail_streak, _em_disabled
    try:
        import akshare as ak
    except ImportError:
        print("错误: 缺少依赖 akshare。安装: pip install akshare", file=sys.stderr)
        sys.exit(2)
    if source == "em":
        return _fetch_bars_em(ak, code, start_date, end_date)
    if source == "tx":
        return _fetch_bars_tx(ak, code, start_date, end_date)
    if source != "auto":
        raise ValueError(f"未知数据源: {source!r}（可选 auto/em/tx）")
    if _em_disabled:
        return _fetch_bars_tx(ak, code, start_date, end_date)
    try:
        df = _fetch_bars_em(ak, code, start_date, end_date)
    except Exception as em_exc:
        _em_fail_streak += 1
        if _em_fail_streak >= EM_FAIL_LIMIT and not _em_disabled:
            _em_disabled = True
            print(
                f"警告: 东财连续失败 {EM_FAIL_LIMIT} 次，本次运行后续全部改用腾讯源",
                file=sys.stderr,
            )
        print(f"警告: {code} 东财日线失败（{em_exc}），切换腾讯源", file=sys.stderr)
        return _fetch_bars_tx(ak, code, start_date, end_date)
    _em_fail_streak = 0
    return df


def _today() -> str:
    return datetime.now().strftime("%Y%m%d")


def _session_complete(now: datetime | None = None) -> bool:
    """当日收盘数据是否已可用（15:05 之后）。"""
    now = now or datetime.now()
    return now.hour * 60 + now.minute >= 15 * 60 + 5


def _drop_partial_today(df: pd.DataFrame) -> pd.DataFrame:
    """丢弃当天尚未收盘的半根日线，避免盘中筛选把不完整 K 线写进缓存。"""
    if df.empty:
        return df
    cutoff = pd.Timestamp(_today())
    return df[pd.to_datetime(df["date"]) < cutoff]


def _basis_changed(cached: pd.DataFrame, new: pd.DataFrame) -> bool:
    """重叠区收盘价是否因除权除息发生复权口径变化（差异 >0.1%）。"""
    if cached.empty or new is None or new.empty:
        return False
    old = cached.set_index("date")["close"]
    fresh = new.set_index("date")["close"].reindex(old.index).dropna()
    if fresh.empty:
        return False
    ratio = fresh / old.loc[fresh.index]
    return bool(ratio.sub(1).abs().gt(0.001).fillna(False).any())


def get_daily_bars(code: str, days: int = 300, source: str = "auto") -> pd.DataFrame:
    BARS_DIR.mkdir(parents=True, exist_ok=True)
    path = BARS_DIR / f"{code}.csv"
    today = _today()
    complete = _session_complete()
    # 盘中只补到昨天：当天半根 K 线既不落盘也不重复拉取，避免每次筛选都全量请求
    end = today if complete else (pd.Timestamp(today) - pd.Timedelta(days=1)).strftime("%Y%m%d")
    try:
        if path.exists():
            cached = pd.read_csv(path, parse_dates=["date"])
            last = cached["date"].max()
            start = (last + pd.Timedelta(days=1)).strftime("%Y%m%d")
            changed = False
            if start <= end:
                # 多取 10 个自然日做重叠校验：除权除息后历史复权口径会变，
                # 仅追加新行会在缓存里留下断层，必须全量重拉。
                overlap_start = (last - pd.Timedelta(days=10)).strftime("%Y%m%d")
                new = _fetch_bars(code, overlap_start, end, source=source)
                keep = max(days, CACHE_KEEP_ROWS)  # 缓存文件保留长历史，仅返回窗口按参数
                if _basis_changed(cached, new):
                    full_start = (pd.Timestamp.now() - pd.Timedelta(days=550)).strftime("%Y%m%d")
                    new = _fetch_bars(code, full_start, end, source=source)
                    cached = new.sort_values("date").tail(keep)
                else:
                    cached = (
                        pd.concat([cached, new])
                        .drop_duplicates("date")
                        .sort_values("date")
                        .tail(keep)
                    )
                changed = True
            if not complete:
                trimmed = _drop_partial_today(cached)
                changed = changed or len(trimmed) != len(cached)
                cached = trimmed
            if changed:
                cached.to_csv(path, index=False)
            return cached.tail(days).reset_index(drop=True)
        # 首拉只取约 550 个自然日（约 380 个交易日），足够 tail(300) 窗口
        start = (pd.Timestamp.now() - pd.Timedelta(days=550)).strftime("%Y%m%d")
        df = _fetch_bars(code, start, end, source=source).sort_values("date")
        keep = max(days, CACHE_KEEP_ROWS)
        if not complete:
            df = _drop_partial_today(df)
        if not df.empty:  # 空不写缓存，停牌/新股/无效代码下次运行可自愈
            df.tail(keep).to_csv(path, index=False)
        return df.tail(days).reset_index(drop=True)
    except Exception as exc:
        print(f"警告: {code} 日线获取失败（{exc}），跳过", file=sys.stderr)
        return pd.DataFrame(columns=BAR_COLUMNS_EN)


def load_cached_bars(code: str, days: int = 300) -> pd.DataFrame | None:
    """只读日线缓存文件，不联网、不写盘；无缓存或读取失败返回 None。

    用于趋势模板前置等"先用现有缓存粗筛"的场景：全市场扫描时不需要为
    每只票都联网刷新，先用缓存把 97%+ 的票淘汰掉，再对少数通过票走
    update_bars_cache 刷新。
    """
    path = BARS_DIR / f"{code}.csv"
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path, parse_dates=["date"])
    except (OSError, pd.errors.ParserError, ValueError):
        return None
    if df.empty:
        return None
    return df.tail(days).reset_index(drop=True)


def update_bars_cache(
    codes: list[str], days: int = 300, pause: float = 0.3, source: str = "auto"
) -> dict:
    """增量刷新日线缓存。缓存已到目标日期的票直接跳过（不联网、不 sleep）。

    目标日期口径与 get_daily_bars 一致：盘中（15:05 前）为昨天，收盘后为今天。
    跳过逻辑使全市场刷新（3000+ 只）的成本从"每只 sleep"降到"仅过期票联网"。
    """
    ok, failed = 0, []
    today = _today()
    complete = _session_complete()
    end = today if complete else (pd.Timestamp(today) - pd.Timedelta(days=1)).strftime("%Y%m%d")
    end_ts = pd.Timestamp(end)
    for code in codes:
        path = BARS_DIR / f"{code}.csv"
        if path.exists():
            try:
                last = pd.read_csv(path, usecols=["date"], parse_dates=["date"])["date"].max()
                if last >= end_ts:
                    ok += 1
                    continue
            except (OSError, pd.errors.ParserError, ValueError):
                pass  # 缓存损坏时走正常刷新路径
        df = get_daily_bars(code, days, source=source)
        if df.empty:
            failed.append(code)
        else:
            ok += 1
        time.sleep(pause)
    return {"ok": ok, "failed": failed}
