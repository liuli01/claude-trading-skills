# A 股筛选器第一阶段实现计划：数据层 + 动量突破筛选

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建 A 股统一数据层（腾讯快照 + akshare 日线缓存）和动量突破筛选器（趋势模板 + 波动收缩），两阶段全市场筛选。

**Architecture:** `data_layer.py` 只负责数据获取与 CSV 缓存；`screen_momentum.py` 只负责筛选逻辑与报告输出。腾讯批量行情解析复用已有的 `scripts/a_share_quote.py`。

**Tech Stack:** Python 3.12 stdlib + akshare 1.18.64 + pandas 3.0.3（均已安装）；pytest 测试不走网络。

**设计依据：** `docs/superpowers/specs/2026-12-01-ashare-screener-phase1-design.md`（含两处事实修正：快照源改腾讯、趋势模板需 ≥240 根 K 线）

## Global Constraints

- 错误信息走 stderr；退出码 0 成功 / 1 错误 / 2 缺依赖
- 所有网络请求必须可 mock；pytest 测试严禁走真实网络
- 缓存目录 `data/ashare/`（已加入 .gitignore），一律用 CSV
- 腾讯批量请求：每批 80 只、批间 sleep ≥0.15s；akshare 日线：间隔 ≥0.3s，失败指数退避重试 3 次
- **代理逃生舱：** 所有网络层（urllib / akshare 内部 requests）默认遵守 `HTTP_PROXY`/`HTTPS_PROXY` 环境变量，无需代码改动即可走代理；若观察到持续限流，参考 `E:\ObsidianVaults\AIVault-Code\py\finance-ontology-v2\core\proxy\` 的代理池（`proxy_context` 模式）做按请求轮换（见 Task 9）
- 输出报告用中文，写入 `reports/`
- 股票代码内部格式：6 位数字（如 `600519`）；腾讯格式带前缀（`sh600519`）只在请求边界使用
- 名录只保留沪深 A 股：代码以 000/001/002/003/300/301/600/601/603/605/688 开头

---

### Task 1: data_layer — 名录与代码规则

**Files:**
- Create: `scripts/ashare/data_layer.py`
- Test: `scripts/ashare/tests/test_data_layer.py`

**Interfaces:**
- Produces:
  - `is_tradable_a_share(code: str) -> bool`
  - `symbol_of(code: str) -> str`（`600519` → `sh600519`；不可交易代码抛 ValueError）
  - `get_universe(refresh: bool = False) -> pd.DataFrame`，列：`code`（6位str）、`name`、`symbol`（腾讯格式）
  - 模块级常量 `CACHE_DIR / SNAPSHOT_DIR / BARS_DIR / UNIVERSE_FILE: Path`

- [ ] **Step 1: 写失败测试**

```python
"""scripts/ashare/tests/test_data_layer.py"""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/ashare
import data_layer as dl


@pytest.mark.parametrize("code", ["000001", "002194", "300750", "600519", "688981", "601318"])
def test_tradable_codes(code):
    assert dl.is_tradable_a_share(code) is True


@pytest.mark.parametrize("code", ["430047", "830799", "920001", "900901", "200002", "689009"])
def test_non_tradable_codes(code):
    # 北交所(4/8/920)、B股(900/200)、CDR(689) 全部排除
    assert dl.is_tradable_a_share(code) is False


def test_symbol_of():
    assert dl.symbol_of("600519") == "sh600519"
    assert dl.symbol_of("002194") == "sz002194"
    with pytest.raises(ValueError):
        dl.symbol_of("430047")


def test_universe_caching(tmp_path, monkeypatch):
    fixture = pd.DataFrame({"code": ["600519", "000001"], "name": ["贵州茅台", "平安银行"]})
    monkeypatch.setattr(dl, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(dl, "UNIVERSE_FILE", tmp_path / "universe.csv")
    monkeypatch.setattr(dl, "_fetch_universe", lambda: fixture)
    df1 = dl.get_universe(refresh=True)
    monkeypatch.setattr(dl, "_fetch_universe", lambda: pytest.fail("不应再次请求网络"))
    df2 = dl.get_universe()
    assert list(df2["code"]) == ["600519", "000001"]
    assert list(df2["symbol"]) == ["sh600519", "sz000001"]
```

- [ ] **Step 2: 运行确认失败**

Run: `python -m pytest scripts/ashare/tests/test_data_layer.py -v`
Expected: FAIL，`ModuleNotFoundError: No module named 'data_layer'`

- [ ] **Step 3: 实现**

```python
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
import a_share_quote as tq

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
```

- [ ] **Step 4: 运行确认通过**

Run: `python -m pytest scripts/ashare/tests/test_data_layer.py -v`
Expected: 9 个测试 PASS

- [ ] **Step 5: 提交**

```bash
git add scripts/ashare/
git commit -m "feat(ashare): 数据层名录与沪深A股代码规则"
```

---

### Task 2: data_layer — 腾讯批量快照

**Files:**
- Modify: `scripts/ashare/data_layer.py`
- Test: `scripts/ashare/tests/test_data_layer.py`

**Interfaces:**
- Consumes: Task 1 的 `get_universe()`；`tq.http_get(url, timeout)`、`tq.TENCENT_QUOTE_URL`、`tq.parse_tencent_response(text)`（来自 `scripts/a_share_quote.py`）
- Produces:
  - `get_snapshot(refresh: bool = False) -> pd.DataFrame`，每行一只股票，列为 `tq.parse_quote` 返回的全部键（`symbol/code/name/price/change_pct/volume_lots/turnover_wan/turnover_rate/pe_ttm/pb/float_mv_yi/total_mv_yi/high_52w/low_52w/...`）
  - `_fetch_snapshot(symbols: list[str], batch: int = 80, pause: float = 0.15, timeout: float = 10.0) -> pd.DataFrame`

- [ ] **Step 1: 追加失败测试**

```python
def test_snapshot_uses_daily_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "SNAPSHOT_DIR", tmp_path)
    fixture = pd.DataFrame([{"symbol": "sh600519", "code": "600519", "name": "贵州茅台",
                             "price": 1465.0, "turnover_rate": 0.1, "float_mv_yi": 18313.7,
                             "volume_lots": 12950, "is_index": False}])
    calls = []
    monkeypatch.setattr(dl, "_fetch_snapshot", lambda symbols: calls.append(symbols) or fixture)
    monkeypatch.setattr(dl, "get_universe", lambda refresh=False: pd.DataFrame(
        {"code": ["600519"], "name": ["贵州茅台"], "symbol": ["sh600519"]}))
    df1 = dl.get_snapshot(refresh=True)
    assert len(calls) == 1
    df2 = dl.get_snapshot()  # 同日第二次必须读缓存
    assert len(calls) == 1
    assert df2.iloc[0]["price"] == 1465.0


def test_fetch_snapshot_batches_and_parses(monkeypatch):
    line = ('v_sh600519="1~贵州茅台~600519~1463.41~1465.50~1464.33~11827~5653~6173~'
            '1463.47~2~1463.44~1~1463.42~1~1463.39~1~1463.27~1~1464.83~4~1464.96~1~'
            '1465.00~5~1465.19~4~1465.34~4~~20261201102851~-2.09~-0.14~1471.10~1450.10~'
            '1463.41/11827/1727510455~11827~172751~0.09~22.27~~1471.10~1450.10~1.43~'
            '18293.82~18293.82~6.75~1612.05~1318.95~1.15~-12~1460.67~21.28~22.22~~'
            '~-0.06~172751.0455~0.0000~0~   A~GP-A~8.47~0.23~3.55~30.29~26.74~1539.98~'
            '1151.01~0.39~-1.12~12.61~1250081601~1250081601~-50.00~6.90~1250081601~'
            '~~4.83~0.00~~CNY~0~___D__F__N~1463.08~5~";')
    monkeypatch.setattr(dl.tq, "http_get", lambda url, timeout: line.encode("gbk"))
    monkeypatch.setattr(dl.time, "sleep", lambda s: None)
    df = dl._fetch_snapshot(["sh600519"], batch=80)
    assert df.iloc[0]["name"] == "贵州茅台"
    assert df.iloc[0]["price"] == pytest.approx(1463.41)
```

- [ ] **Step 2: 运行确认失败**

Run: `python -m pytest scripts/ashare/tests/test_data_layer.py -v -k snapshot`
Expected: FAIL，`AttributeError: module 'data_layer' has no attribute '_fetch_snapshot'`

- [ ] **Step 3: 追加实现**

```python
def _fetch_snapshot(symbols: list[str], batch: int = 80, pause: float = 0.15,
                    timeout: float = 10.0) -> pd.DataFrame:
    """腾讯批量行情全市场快照。批间 sleep 防限流，单批失败重试 3 次后跳过。"""
    quotes: list[dict] = []
    for i in range(0, len(symbols), batch):
        part = symbols[i : i + batch]
        url = tq.TENCENT_QUOTE_URL.format(symbols=",".join(part))
        for attempt in range(3):
            try:
                text = tq.http_get(url, timeout).decode("gbk", errors="replace")
                q, errors = tq.parse_tencent_response(text)
                quotes.extend(q)
                for e in errors:
                    print(f"警告: {e}", file=sys.stderr)
                break
            except OSError as exc:
                if attempt == 2:
                    print(f"警告: 批次 {part[0]}..{part[-1]} 跳过（{exc}）", file=sys.stderr)
                else:
                    time.sleep(2**attempt)
        time.sleep(pause)
    return pd.DataFrame(quotes)


def get_snapshot(refresh: bool = False) -> pd.DataFrame:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    path = SNAPSHOT_DIR / f"snapshot_{datetime.now():%Y%m%d}.csv"
    if not refresh and path.exists():
        return pd.read_csv(path, dtype={"code": str})
    universe = get_universe()
    df = _fetch_snapshot(list(universe["symbol"]))
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return df
```

- [ ] **Step 4: 运行确认通过**

Run: `python -m pytest scripts/ashare/tests/test_data_layer.py -v -k snapshot`
Expected: 2 个测试 PASS

- [ ] **Step 5: 提交**

```bash
git add scripts/ashare/
git commit -m "feat(ashare): 腾讯批量快照与按日缓存"
```

---

### Task 3: data_layer — 日线增量缓存

**Files:**
- Modify: `scripts/ashare/data_layer.py`
- Test: `scripts/ashare/tests/test_data_layer.py`

**Interfaces:**
- Consumes: akshare `stock_zh_a_hist(symbol, period="daily", start_date, end_date, adjust="qfq")`，中文列名 `日期/开盘/收盘/最高/最低/成交量/成交额/振幅/涨跌幅/换手率`
- Produces:
  - `get_daily_bars(code: str, days: int = 300) -> pd.DataFrame`：英文列 `date(datetime64)/open/close/high/low/volume_lots/amount/amplitude_pct/change_pct/turnover_rate`，按 date 升序，最多 days 行；失败返回空 DataFrame 并 stderr warning
  - `update_bars_cache(codes: list[str], days: int = 300, pause: float = 0.3) -> dict`，返回 `{"ok": n, "failed": [codes]}`

- [ ] **Step 1: 追加失败测试**

```python
def _akshare_fixture(start: str = "2026-11-27") -> pd.DataFrame:
    return pd.DataFrame({
        "日期": pd.to_datetime([start, "2026-11-30", "2026-12-01"]),
        "开盘": [100.0, 101.0, 102.0], "收盘": [101.0, 102.0, 103.0],
        "最高": [101.5, 102.5, 103.5], "最低": [99.5, 100.5, 101.5],
        "成交量": [1000, 1100, 900], "成交额": [1e5, 1.1e5, 0.9e5],
        "振幅": [2.0, 2.0, 2.0], "涨跌幅": [1.0, 0.99, 0.98],
        "涨跌额": [1.0, 1.0, 1.0], "换手率": [0.5, 0.5, 0.5],
    })


def test_daily_bars_incremental(tmp_path, monkeypatch):
    bars_dir = tmp_path / "bars"
    bars_dir.mkdir()
    monkeypatch.setattr(dl, "BARS_DIR", bars_dir)
    existing = _akshare_fixture().rename(columns=dl.BAR_RENAME)[dl.BAR_COLUMNS_EN]
    existing.tail(1).to_csv(bars_dir / "600519.csv", index=False)  # 缓存里已有 12-01
    fetched = []

    class FakeAk:
        @staticmethod
        def stock_zh_a_hist(symbol, period, start_date, end_date, adjust):
            fetched.append(start_date)
            return _akshare_fixture()

    monkeypatch.setitem(sys.modules, "akshare", FakeAk)
    monkeypatch.setattr(dl, "_today", lambda: "20261205")  # 冻结“今天”
    df = dl.get_daily_bars("600519")
    assert list(df.columns) == dl.BAR_COLUMNS_EN
    assert df.iloc[-1]["close"] == 103.0
    # 缓存最新日期是 2026-12-01，增量请求应从 2026-12-02 开始
    assert fetched == ["20261202"]


def test_daily_bars_failure_returns_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)

    class BrokenAk:
        @staticmethod
        def stock_zh_a_hist(**kwargs):
            raise ConnectionError("boom")

    monkeypatch.setitem(sys.modules, "akshare", BrokenAk)
    monkeypatch.setattr(dl.time, "sleep", lambda s: None)
    df = dl.get_daily_bars("999999")
    assert df.empty
```

- [ ] **Step 2: 运行确认失败**

Run: `python -m pytest scripts/ashare/tests/test_data_layer.py -v -k daily_bars`
Expected: FAIL，`AttributeError`

- [ ] **Step 3: 追加实现**

```python
BAR_RENAME = {"日期": "date", "开盘": "open", "收盘": "close", "最高": "high",
              "最低": "low", "成交量": "volume_lots", "成交额": "amount",
              "振幅": "amplitude_pct", "涨跌幅": "change_pct", "换手率": "turnover_rate"}
BAR_COLUMNS_EN = ["date", "open", "close", "high", "low", "volume_lots",
                  "amount", "amplitude_pct", "change_pct", "turnover_rate"]


def _fetch_bars(code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """拉单票前复权日线，指数退避重试 3 次；失败抛最后一次异常。"""
    try:
        import akshare as ak
    except ImportError:
        print("错误: 缺少依赖 akshare。安装: pip install akshare", file=sys.stderr)
        sys.exit(2)
    for attempt in range(3):
        try:
            df = ak.stock_zh_a_hist(symbol=code, period="daily",
                                    start_date=start_date, end_date=end_date, adjust="qfq")
            break
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2**attempt)
    df = df.rename(columns=BAR_RENAME)
    df["date"] = pd.to_datetime(df["date"])
    return df[BAR_COLUMNS_EN]


def _today() -> str:
    return datetime.now().strftime("%Y%m%d")


def get_daily_bars(code: str, days: int = 300) -> pd.DataFrame:
    BARS_DIR.mkdir(parents=True, exist_ok=True)
    path = BARS_DIR / f"{code}.csv"
    today = _today()
    try:
        if path.exists():
            cached = pd.read_csv(path, parse_dates=["date"])
            last = cached["date"].max()
            start = (last + pd.Timedelta(days=1)).strftime("%Y%m%d")
            if start <= today:
                new = _fetch_bars(code, start, today)
                cached = (pd.concat([cached, new]).drop_duplicates("date")
                          .sort_values("date").tail(days))
                cached.to_csv(path, index=False)
            return cached.tail(days).reset_index(drop=True)
        df = _fetch_bars(code, "19900101", today).tail(days)
        df.to_csv(path, index=False)
        return df.reset_index(drop=True)
    except Exception as exc:
        print(f"警告: {code} 日线获取失败（{exc}），跳过", file=sys.stderr)
        return pd.DataFrame(columns=BAR_COLUMNS_EN)


def update_bars_cache(codes: list[str], days: int = 300, pause: float = 0.3) -> dict:
    ok, failed = 0, []
    for code in codes:
        df = get_daily_bars(code, days)
        if df.empty:
            failed.append(code)
        else:
            ok += 1
        time.sleep(pause)
    return {"ok": ok, "failed": failed}
```

注意：`test_daily_bars_incremental` 里 fixture 的 `_akshare_fixture()` 返回值包含了缓存已有的 12-01 行——`drop_duplicates("date")` 会去重，最终最后一行 close=103.0 不变，断言依然成立。这是有意为之（东财增量拉取会重叠边界日期）。

- [ ] **Step 4: 运行确认通过**

Run: `python -m pytest scripts/ashare/tests/test_data_layer.py -v`
Expected: 全部 PASS

- [ ] **Step 5: 提交**

```bash
git add scripts/ashare/
git commit -m "feat(ashare): 日线增量缓存（前复权，指数退避重试）"
```

---

### Task 4: screen_momentum — 粗筛

**Files:**
- Create: `scripts/ashare/screen_momentum.py`
- Test: `scripts/ashare/tests/test_screen_momentum.py`

**Interfaces:**
- Consumes: `data_layer.get_snapshot()` 的 DataFrame
- Produces: `coarse_filter(snapshot: pd.DataFrame, min_price=3.0, max_price=300.0, min_float_mv_yi=20.0, min_turnover_rate=0.5) -> pd.DataFrame`

- [ ] **Step 1: 写失败测试**

```python
"""scripts/ashare/tests/test_screen_momentum.py"""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import screen_momentum as sm


def _snapshot_fixture() -> pd.DataFrame:
    rows = [
        # code, name, price, turnover_rate, float_mv_yi, volume_lots → 期望保留?
        # 注：600519 价格原写 1465.0 与 max_price=300 矛盾，已修正为 165.0
        ("600519", "贵州茅台", 165.0, 0.5, 18313.7, 12950, True),
        ("002194", "武汉凡谷", 9.38, 4.59, 48.27, 236328, True),
        ("600001", "ST测试", 5.0, 2.0, 50.0, 1000, False),      # ST
        ("600002", "停牌股", 10.0, 2.0, 50.0, 0, False),        # 停牌(量=0)
        ("600003", "低价股", 2.5, 2.0, 50.0, 1000, False),      # 价格<3
        ("600004", "小市值", 10.0, 2.0, 15.0, 1000, False),     # 流通市值<20亿
        ("600005", "冷门股", 10.0, 0.3, 50.0, 1000, False),     # 换手率<0.5
        ("600006", "高价股", 350.0, 2.0, 50.0, 1000, False),    # 价格>300
    ]
    return pd.DataFrame(rows, columns=["code", "name", "price", "turnover_rate",
                                       "float_mv_yi", "volume_lots", "keep"])


def test_coarse_filter():
    df = _snapshot_fixture()
    result = sm.coarse_filter(df)
    kept = set(result["code"])
    expected = set(df[df["keep"]]["code"])
    assert kept == expected
```

- [ ] **Step 2: 运行确认失败**

Run: `python -m pytest scripts/ashare/tests/test_screen_momentum.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 实现（粗筛部分）**

```python
"""A股动量突破筛选器：两阶段（快照粗筛 → 日线精筛）。"""

from __future__ import annotations

import pandas as pd


def coarse_filter(snapshot: pd.DataFrame, min_price: float = 3.0, max_price: float = 300.0,
                  min_float_mv_yi: float = 20.0, min_turnover_rate: float = 0.5) -> pd.DataFrame:
    """Stage 1 粗筛：排除 ST/停牌，保留价格/流通市值/换手率达标者。"""
    mask = (
        ~snapshot["name"].astype(str).str.contains("ST", na=False)
        & snapshot["price"].between(min_price, max_price)
        & (snapshot["float_mv_yi"] >= min_float_mv_yi)
        & (snapshot["turnover_rate"] >= min_turnover_rate)
        & (snapshot["volume_lots"].fillna(0) > 0)
    )
    return snapshot[mask].reset_index(drop=True)
```

- [ ] **Step 4: 运行确认通过** → PASS

- [ ] **Step 5: 提交** `git commit -m "feat(ashare): 粗筛规则（ST/停牌/价格/市值/换手率）"`

---

### Task 5: screen_momentum — 趋势模板

**Files:**
- Modify: `scripts/ashare/screen_momentum.py`
- Test: `scripts/ashare/tests/test_screen_momentum.py`

**Interfaces:**
- Consumes: `data_layer.get_daily_bars()` 返回的 bars DataFrame
- Produces: `trend_template(bars: pd.DataFrame) -> dict`，键：`pass(bool), above_ma50_ma150, ma200_rising, near_52w_high, above_52w_low_30`（全 bool）

- [ ] **Step 1: 追加失败测试**

```python
import numpy as np


def make_bars(closes, spread=0.01, vol=1000) -> pd.DataFrame:
    """合成 bars：high/low 围绕 close ±spread，用于离线测试。"""
    closes = np.asarray(closes, dtype=float)
    return pd.DataFrame({
        "date": pd.date_range("2025-01-01", periods=len(closes), freq="B"),
        "open": closes, "close": closes,
        "high": closes * (1 + spread), "low": closes * (1 - spread),
        "volume_lots": np.full(len(closes), vol), "amount": closes * vol,
        "amplitude_pct": spread * 200, "change_pct": 0.0, "turnover_rate": 1.0,
    })


def test_trend_template_pass_on_uptrend():
    # 250 根稳定上升 K 线：趋势模板应全部通过
    closes = np.linspace(100, 180, 250)
    result = sm.trend_template(make_bars(closes))
    assert result["pass"] is True


def test_trend_template_fail_on_downtrend():
    closes = np.linspace(180, 100, 250)
    result = sm.trend_template(make_bars(closes))
    assert result["pass"] is False
    assert result["above_ma50_ma150"] is False


def test_trend_template_fail_on_insufficient_bars():
    result = sm.trend_template(make_bars(np.linspace(100, 150, 120)))
    assert result["pass"] is False
```

- [ ] **Step 2: 运行确认失败** → `AttributeError: ... no attribute 'trend_template'`

- [ ] **Step 3: 追加实现**

```python
MIN_BARS = 240


def trend_template(bars: pd.DataFrame) -> dict:
    """Minervini Stage 2 简化版趋势模板。bars 按 date 升序。"""
    fail = {"pass": False, "above_ma50_ma150": False, "ma200_rising": False,
            "near_52w_high": False, "above_52w_low_30": False}
    if len(bars) < MIN_BARS:
        return fail
    close = bars["close"]
    ma50 = close.rolling(50).mean().iloc[-1]
    ma150 = close.rolling(150).mean().iloc[-1]
    ma200 = close.rolling(200).mean()
    c = close.iloc[-1]
    year = close.tail(250)
    conds = {
        "above_ma50_ma150": bool(c > ma50 > ma150),
        "ma200_rising": bool(ma200.iloc[-1] > ma200.iloc[-21]),
        "near_52w_high": bool(c >= year.max() * 0.75),
        "above_52w_low_30": bool(c >= year.min() * 1.30),
    }
    conds["pass"] = all(conds.values())
    return conds
```

- [ ] **Step 4: 运行确认通过** → 3 个测试 PASS

- [ ] **Step 5: 提交** `git commit -m "feat(ashare): 趋势模板（Stage 2 简化版）"`

---

### Task 6: screen_momentum — 波动收缩 + pivot + 评级

**Files:**
- Modify: `scripts/ashare/screen_momentum.py`
- Test: `scripts/ashare/tests/test_screen_momentum.py`

**Interfaces:**
- Consumes: bars DataFrame
- Produces:
  - `vcp_contraction(bars: pd.DataFrame) -> dict`，键：`range_5d/range_10d/range_20d(float, %)、contracting(bool)、volume_drying(bool)`
  - `pivot_info(bars: pd.DataFrame) -> dict`，键：`pivot(float)、distance_to_pivot_pct(float)、near_pivot(bool)`
  - `grade(trend: dict, contraction: dict, pivot: dict) -> str | None`：trend 不过 → None；三项全满足 → "A"；缺 1 项 → "B"；缺 2 项 → "C"；缺 3 项 → None

- [ ] **Step 1: 追加失败测试**

```python
def _base_bars() -> pd.DataFrame:
    """先 250 根上升趋势，尾部 20 根波动逐级收敛且缩量。"""
    up = np.linspace(100, 180, 250)
    closes = np.concatenate([up, [180, 185, 178, 183, 180.5, 182, 181, 181.8, 181.2,
                                  181.6, 181.3, 181.5, 181.4, 181.5, 181.4, 181.5,
                                  181.4, 181.5, 181.4, 181.5]])
    bars = make_bars(closes, vol=1000)
    # 尾部 5 根缩量
    bars.loc[bars.index[-5:], "volume_lots"] = 500
    # 尾部构造收缩的高低点：前 15 根 spread 大，后 5 根极小
    bars.loc[bars.index[-20:-5], "high"] = bars["close"][-20:-5] * 1.03
    bars.loc[bars.index[-20:-5], "low"] = bars["close"][-20:-5] * 0.97
    bars.loc[bars.index[-5:], "high"] = bars["close"][-5:] * 1.002
    bars.loc[bars.index[-5:], "low"] = bars["close"][-5:] * 0.998
    return bars


def test_vcp_contraction_detects_tightening():
    result = sm.vcp_contraction(_base_bars())
    assert result["range_5d"] < result["range_10d"] < result["range_20d"]
    assert result["contracting"] is True
    assert result["volume_drying"] is True


def test_vcp_contraction_rejects_expansion():
    bars = _base_bars()
    bars.loc[bars.index[-5:], "high"] = bars["close"][-5:] * 1.10  # 尾部放大波动
    bars.loc[bars.index[-5:], "low"] = bars["close"][-5:] * 0.90
    assert sm.vcp_contraction(bars)["contracting"] is False


def test_pivot_and_grade():
    bars = _base_bars()
    pivot = sm.pivot_info(bars)
    assert pivot["pivot"] == pytest.approx(bars["high"].tail(20).max())
    assert pivot["near_pivot"] is True
    g = sm.grade({"pass": True}, sm.vcp_contraction(bars), pivot)
    assert g == "A"


def test_grade_rules():
    assert sm.grade({"pass": False}, {}, {}) is None
    t = {"pass": True}
    two_true = {"contracting": True, "volume_drying": True}
    assert sm.grade(t, two_true, {"near_pivot": False}) == "B"
    assert sm.grade(t, {"contracting": False, "volume_drying": False}, {"near_pivot": False}) is None
```

- [ ] **Step 2: 运行确认失败** → `AttributeError`

- [ ] **Step 3: 追加实现**

```python
def vcp_contraction(bars: pd.DataFrame) -> dict:
    """VCP 简化版：5/10/20 日振幅逐级收敛 + 缩量。"""
    recent = bars.tail(20)
    last_close = recent["close"].iloc[-1]

    def window_range(n: int) -> float:
        w = recent.tail(n)
        return float((w["high"].max() - w["low"].min()) / last_close * 100)

    r5, r10, r20 = window_range(5), window_range(10), window_range(20)
    v5 = float(recent["volume_lots"].tail(5).mean())
    v20 = float(recent["volume_lots"].mean())
    return {"range_5d": r5, "range_10d": r10, "range_20d": r20,
            "contracting": bool(r5 < r10 < r20), "volume_drying": bool(v5 < v20)}


def pivot_info(bars: pd.DataFrame) -> dict:
    pivot = float(bars["high"].tail(20).max())
    c = float(bars["close"].iloc[-1])
    dist = (pivot - c) / pivot * 100
    return {"pivot": pivot, "distance_to_pivot_pct": float(dist), "near_pivot": bool(dist <= 5.0)}


def grade(trend: dict, contraction: dict, pivot: dict) -> str | None:
    if not trend.get("pass"):
        return None
    misses = [not contraction.get("contracting"), not contraction.get("volume_drying"),
              not pivot.get("near_pivot")].count(True)
    return {0: "A", 1: "B", 2: "C"}.get(misses)
```

- [ ] **Step 4: 运行确认通过** → PASS

- [ ] **Step 5: 提交** `git commit -m "feat(ashare): 波动收缩/pivot/评级逻辑"`

---

### Task 7: screen_momentum — CLI 与报告输出

**Files:**
- Modify: `scripts/ashare/screen_momentum.py`
- Test: `scripts/ashare/tests/test_screen_momentum.py`

**Interfaces:**
- Consumes: 以上全部 + `data_layer.get_snapshot/get_daily_bars/update_bars_cache`
- Produces: `main(argv: list[str] | None = None) -> int`；报告文件 `ashare_momentum_YYYYMMDD.md/.json`

- [ ] **Step 1: 追加失败测试**

```python
def test_write_report(tmp_path):
    candidates = [{
        "code": "600519", "name": "贵州茅台", "price": 1465.0, "change_pct": 0.35,
        "grade": "A", "pivot": 1480.0, "distance_to_pivot_pct": 1.01,
        "range_5d": 1.2, "range_10d": 3.4, "range_20d": 6.8,
        "trend": {"above_ma50_ma150": True}, "contracting": True, "volume_drying": True,
    }]
    md_path, json_path = sm.write_report(candidates, tmp_path, date_str="20261201")
    assert md_path.name == "ashare_momentum_20261201.md"
    import json
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["count"] == 1 and data["candidates"][0]["grade"] == "A"
    text = md_path.read_text(encoding="utf-8")
    assert "贵州茅台" in text and "A" in text
```

- [ ] **Step 2: 运行确认失败** → `AttributeError`

- [ ] **Step 3: 追加实现**

```python
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import data_layer as dl


def _fmt(v, spec: str = ".2f") -> str:
    return format(v, spec) if v is not None else "-"


def write_report(candidates: list[dict], output_dir: Path, date_str: str):
    md_path = output_dir / f"ashare_momentum_{date_str}.md"
    json_path = output_dir / f"ashare_momentum_{date_str}.json"
    output_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# A 股动量突破筛选报告（{date_str}）",
        "",
        f"入选 {len(candidates)} 只（趋势模板通过，按评级与距 pivot 幅度排序）",
        "",
        "| 代码 | 名称 | 现价 | 涨跌幅% | 收缩比(5/20日) | pivot | 距pivot% | 评级 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in candidates:
        ratio = f"{c['range_5d']:.1f}/{c['range_20d']:.1f}"
        lines.append(f"| {c['code']} | {c['name']} | {_fmt(c.get('price'))} "
                     f"| {_fmt(c.get('change_pct'), '+.2f')} "
                     f"| {ratio} | {c['pivot']:.2f} | {c['distance_to_pivot_pct']:.1f} | {c['grade']} |")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    payload = {"date": date_str, "count": len(candidates), "candidates": candidates}
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return md_path, json_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股动量突破筛选（趋势模板+波动收缩）")
    parser.add_argument("--refresh-snapshot", action="store_true", help="强制刷新当日快照")
    parser.add_argument("--min-turnover-rate", type=float, default=0.5)
    parser.add_argument("--min-float-mv-yi", type=float, default=20.0)
    parser.add_argument("--max-candidates", type=int, default=400, help="Stage 2 候选上限")
    parser.add_argument("--codes", nargs="*", help="调试用：只跑指定代码（如 600519 002194）")
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    if args.codes:
        candidates = pd.DataFrame({"code": args.codes,
                                   "name": args.codes, "price": [None] * len(args.codes),
                                   "change_pct": [None] * len(args.codes)})
    else:
        snapshot = dl.get_snapshot(refresh=args.refresh_snapshot)
        if snapshot.empty:
            print("错误: 快照为空，无法粗筛", file=sys.stderr)
            return 1
        candidates = coarse_filter(
            snapshot, min_turnover_rate=args.min_turnover_rate,
            min_float_mv_yi=args.min_float_mv_yi).head(args.max_candidates)
    codes = list(candidates["code"])
    print(f"Stage 1 完成: {len(codes)} 只进入 Stage 2，开始拉取日线...")
    result = dl.update_bars_cache(codes)
    print(f"日线更新: 成功 {result['ok']}，失败 {len(result['failed'])}")

    picks = []
    for _, row in candidates.iterrows():
        bars = dl.get_daily_bars(row["code"])
        trend = trend_template(bars)
        if not trend["pass"]:
            continue
        contraction = vcp_contraction(bars)
        pivot = pivot_info(bars)
        g = grade(trend, contraction, pivot)
        if g is None:
            continue
        picks.append({"code": row["code"], "name": row["name"],
                      "price": row.get("price"), "change_pct": row.get("change_pct"),
                      "grade": g, "trend": trend, **contraction, **pivot})
    picks.sort(key=lambda c: (c["grade"], c["distance_to_pivot_pct"]))
    date_str = datetime.now().strftime("%Y%m%d")
    md_path, json_path = write_report(picks, Path(args.output_dir), date_str)
    print(f"\n入选 {len(picks)} 只 | 报告: {md_path} / {json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: 运行确认通过**

Run: `python -m pytest scripts/ashare/tests/ -v`
Expected: 全部 PASS

- [ ] **Step 5: 提交** `git commit -m "feat(ashare): 筛选器 CLI 与中文报告输出"`

---

### Task 8: 实盘验证（小规模 → 全市场）

**Files:** 无新文件；验证用

- [ ] **Step 1: 小范围验证（不走 Stage 1，直接指定代码）**

Run: `python scripts/ashare/screen_momentum.py --codes 600519 002194 300750 601318 --output-dir reports/`
Expected: 退出码 0；4 只票日线拉取成功；报告生成（可能 0 只入选——这些票当前未必在收缩形态中，这本身是正常的）

- [ ] **Step 2: 全市场完整运行**

Run: `python scripts/ashare/screen_momentum.py --output-dir reports/`
Expected: Stage 1 约 1 分钟出候选几百只；Stage 2 约 2–3 分钟；`reports/ashare_momentum_20261201.md` 生成。人工抽查 2–3 只 A 级候选的 K 线图，确认形态合理。

- [ ] **Step 3: 全量测试回归**

Run: `python -m pytest scripts/ashare/tests/ scripts/tests/test_a_share_quote.py -q`
Expected: 全 PASS

- [ ] **Step 4: 提交**

```bash
git add -A scripts/ashare reports/
git commit -m "test(ashare): 全市场实盘验证通过"
```

---

### Task 9（可选增强，仅在实际遇到限流时执行）: 代理轮换

**触发条件：** 实盘运行中东财/腾讯持续返回连接错误或空数据（重试 3 次仍失败的比例 >5%）。当前重试+间隔机制预计足够，**默认不实施**。

**方案：** 参考用户已有项目 `E:\ObsidianVaults\AIVault-Code\py\finance-ontology-v2\core\proxy\` 的代理池设计：

- 该项目代理池为 Django 集成（models/migrations/scheduler），不可直接拷贝文件使用
- 可复用的模式：`middleware.py` 的 `proxy_context`（通过 `HTTP_PROXY` env var 注入，akshare/urllib 无需改代码）和 `ProxySession`（requests 级别注入）
- 最简接入：运行其代理池服务后，本脚本启动前 `set HTTPS_PROXY=http://<pool入口>` 即可；按请求轮换需把 `proxy_context` 模式移植为无 Django 依赖的独立模块（sqlite 存储），届时单独设计

**Files:**（实施时再定）
- Create: `scripts/ashare/proxy_pool.py`（无 Django 依赖的极简版，参考其 manager/verifier/spider 模式）
- Modify: `scripts/ashare/data_layer.py`（`_fetch_snapshot`/`_fetch_bars` 包一层 proxy rotation）

---

## Self-Review 记录

- **Spec 覆盖：** 数据层三函数 → Task 1–3；粗筛 → Task 4；趋势模板/收缩/评级 → Task 5–6；输出/CLI → Task 7；错误处理与防限流 → Task 2–3 实现内嵌；实盘验证 → Task 8。无遗漏。
- **类型一致性：** `get_daily_bars(code)` 收 6 位代码（Task 3）；`get_snapshot` 内部用腾讯格式 symbol（Task 2）；`coarse_filter` 输出含 `code` 列供 Stage 2 使用（Task 7）。一致。
- **已知限制（记录在案，不在本期修）：** akshare 内部 requests 无显式超时，极端情况下单票拉取可能挂起较久；依赖重试兜底。
