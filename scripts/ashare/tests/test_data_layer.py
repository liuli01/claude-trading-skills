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


def test_snapshot_uses_daily_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "SNAPSHOT_DIR", tmp_path)
    fixture = pd.DataFrame(
        [
            {
                "symbol": "sh600519",
                "code": "600519",
                "name": "贵州茅台",
                "price": 1465.0,
                "turnover_rate": 0.1,
                "float_mv_yi": 18313.7,
                "volume_lots": 12950,
                "is_index": False,
            }
        ]
    )
    calls = []
    monkeypatch.setattr(dl, "_fetch_snapshot", lambda symbols: calls.append(symbols) or fixture)
    monkeypatch.setattr(
        dl,
        "get_universe",
        lambda refresh=False: pd.DataFrame(
            {"code": ["600519"], "name": ["贵州茅台"], "symbol": ["sh600519"]}
        ),
    )
    df1 = dl.get_snapshot(refresh=True)
    assert len(calls) == 1
    df2 = dl.get_snapshot()  # 同日第二次必须读缓存
    assert len(calls) == 1
    assert df2.iloc[0]["price"] == 1465.0


def test_fetch_snapshot_batches_and_parses(monkeypatch):
    line = (
        'v_sh600519="1~贵州茅台~600519~1463.41~1465.50~1464.33~11827~5653~6173~'
        "1463.47~2~1463.44~1~1463.42~1~1463.39~1~1463.27~1~1464.83~4~1464.96~1~"
        "1465.00~5~1465.19~4~1465.34~4~~20261201102851~-2.09~-0.14~1471.10~1450.10~"
        "1463.41/11827/1727510455~11827~172751~0.09~22.27~~1471.10~1450.10~1.43~"
        "18293.82~18293.82~6.75~1612.05~1318.95~1.15~-12~1460.67~21.28~22.22~~"
        "~-0.06~172751.0455~0.0000~0~   A~GP-A~8.47~0.23~3.55~30.29~26.74~1539.98~"
        "1151.01~0.39~-1.12~12.61~1250081601~1250081601~-50.00~6.90~1250081601~"
        '~~4.83~0.00~~CNY~0~___D__F__N~1463.08~5~";'
    )
    monkeypatch.setattr(
        dl.tq, "http_get", lambda url, timeout, proxy=None: line.encode("gbk")
    )
    monkeypatch.setattr(dl.time, "sleep", lambda s: None)
    df = dl._fetch_snapshot(["sh600519"], batch=80)
    assert df.iloc[0]["name"] == "贵州茅台"
    assert df.iloc[0]["price"] == pytest.approx(1463.41)


def test_empty_snapshot_not_cached(tmp_path, monkeypatch):
    # 全批次失败（全网故障）时不写空缓存文件，同日后续调用必须重新抓取
    monkeypatch.setattr(dl, "SNAPSHOT_DIR", tmp_path)
    monkeypatch.setattr(
        dl,
        "get_universe",
        lambda refresh=False: pd.DataFrame(
            {"code": ["600519"], "name": ["贵州茅台"], "symbol": ["sh600519"]}
        ),
    )
    fixture = pd.DataFrame(
        [{"symbol": "sh600519", "code": "600519", "name": "贵州茅台", "price": 1465.0}]
    )
    results = [pd.DataFrame(), fixture]  # 第一次空，第二次恢复
    calls = []

    def fake_fetch(symbols):
        calls.append(symbols)
        return results[len(calls) - 1]

    monkeypatch.setattr(dl, "_fetch_snapshot", fake_fetch)
    df1 = dl.get_snapshot(refresh=True)
    assert df1.empty
    assert list(tmp_path.glob("snapshot_*.csv")) == []  # (a) 不创建缓存文件
    df2 = dl.get_snapshot()  # (b) 同日再次调用重新抓取，拿到数据
    assert len(calls) == 2
    assert df2.iloc[0]["price"] == 1465.0


def test_preopen_snapshot_not_cached(tmp_path, monkeypatch):
    # 盘前抓取的快照成交量全 0（集合竞价前）：不得落盘毒化全天缓存，
    # 同日盘中/收盘后的再次调用必须重新抓取
    monkeypatch.setattr(dl, "SNAPSHOT_DIR", tmp_path)
    monkeypatch.setattr(
        dl,
        "get_universe",
        lambda refresh=False: pd.DataFrame(
            {"code": ["600519"], "name": ["贵州茅台"], "symbol": ["sh600519"]}
        ),
    )
    preopen = pd.DataFrame(
        [
            {
                "symbol": "sh600519",
                "code": "600519",
                "name": "贵州茅台",
                "price": 1465.0,
                "volume_lots": 0,
                "turnover_rate": 0.0,
                "is_index": False,
            }
        ]
    )
    live = preopen.assign(volume_lots=12950, turnover_rate=0.1)
    results = [preopen, live]
    calls = []

    def fake_fetch(symbols):
        calls.append(symbols)
        return results[len(calls) - 1]

    monkeypatch.setattr(dl, "_fetch_snapshot", fake_fetch)
    df1 = dl.get_snapshot(refresh=True)
    assert len(df1) == 1
    assert list(tmp_path.glob("snapshot_*.csv")) == []  # 盘前快照不落盘
    df2 = dl.get_snapshot()  # 同日盘中重新抓取，拿到真实成交量
    assert len(calls) == 2
    assert df2.iloc[0]["volume_lots"] == 12950


def _akshare_fixture(start: str = "2026-11-27") -> pd.DataFrame:
    return pd.DataFrame(
        {
            "日期": pd.to_datetime([start, "2026-11-30", "2026-12-01"]),
            "开盘": [100.0, 101.0, 102.0],
            "收盘": [101.0, 102.0, 103.0],
            "最高": [101.5, 102.5, 103.5],
            "最低": [99.5, 100.5, 101.5],
            "成交量": [1000, 1100, 900],
            "成交额": [1e5, 1.1e5, 0.9e5],
            "振幅": [2.0, 2.0, 2.0],
            "涨跌幅": [1.0, 0.99, 0.98],
            "涨跌额": [1.0, 1.0, 1.0],
            "换手率": [0.5, 0.5, 0.5],
        }
    )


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
    # 增量请求从"缓存最新日期前 10 天"开始，用于校验复权口径是否变化
    assert fetched == ["20261121"]


def test_small_days_window_does_not_truncate_cache(tmp_path, monkeypatch):
    """小窗口读取（如 days=160）不得把共享缓存文件截断，否则后续技能拿不到长历史。"""
    bars_dir = tmp_path / "bars"
    bars_dir.mkdir()
    monkeypatch.setattr(dl, "BARS_DIR", bars_dir)
    dates = pd.date_range(end="2026-12-01", periods=300, freq="B")
    rows = pd.DataFrame(
        {
            "date": dates,
            "open": 100.0,
            "close": 100.0,
            "high": 101.0,
            "low": 99.0,
            "volume_lots": 1000.0,
            "amount": float("nan"),
            "amplitude_pct": float("nan"),
            "change_pct": float("nan"),
            "turnover_rate": float("nan"),
        }
    )
    rows.to_csv(bars_dir / "600519.csv", index=False)

    class FakeAk:
        @staticmethod
        def stock_zh_a_hist(symbol, period, start_date, end_date, adjust):
            return pd.DataFrame(
                {
                    "日期": ["2026-12-04"],
                    "开盘": [100.0],
                    "收盘": [102.0],
                    "最高": [102.5],
                    "最低": [99.5],
                    "成交量": [1000],
                    "成交额": [1e5],
                    "振幅": [2.0],
                    "涨跌幅": [1.0],
                    "涨跌额": [1.0],
                    "换手率": [0.5],
                }
            )

    monkeypatch.setitem(sys.modules, "akshare", FakeAk)
    monkeypatch.setattr(dl, "_today", lambda: "20261205")
    df = dl.get_daily_bars("600519", days=160)
    assert len(df) == 160  # 返回窗口按调用方要求
    saved = pd.read_csv(bars_dir / "600519.csv")
    assert len(saved) >= 300  # 磁盘缓存保留长历史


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


def test_daily_bars_empty_first_fetch_not_cached(tmp_path, monkeypatch):
    # 首拉返回空 DataFrame（停牌/新股/无效代码）：不写仅表头缓存，下次运行可自愈
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)
    monkeypatch.setattr(dl, "_today", lambda: "20261205")
    calls = []

    class FlakyAk:
        @staticmethod
        def stock_zh_a_hist(symbol, period, start_date, end_date, adjust):
            calls.append(1)
            if len(calls) == 1:
                return _akshare_fixture().head(0)  # 空 DataFrame，列结构正常
            return _akshare_fixture()

    monkeypatch.setitem(sys.modules, "akshare", FlakyAk)
    df1 = dl.get_daily_bars("600519")
    assert df1.empty  # (b) 返回空 DataFrame
    assert not (tmp_path / "600519.csv").exists()  # (a) 不创建仅表头缓存文件
    df2 = dl.get_daily_bars("600519")  # (c) 下次调用（数据恢复）自愈拿到数据
    assert not df2.empty
    assert df2.iloc[-1]["close"] == 103.0


def test_bars_tencent_fallback(tmp_path, monkeypatch):
    """东财失败时自动切换腾讯源，列名归一化，amount 映射为 volume_lots。"""
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)
    tx_df = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-11-30", "2026-12-01"]),
            "open": [100.0, 101.0],
            "close": [101.0, 102.0],
            "high": [101.5, 102.5],
            "low": [99.5, 100.5],
            "amount": [47754.0, 39808.0],
        }
    )

    class MixedAk:
        @staticmethod
        def stock_zh_a_hist(**kwargs):
            raise ConnectionError("eastmoney down")

        @staticmethod
        def stock_zh_a_hist_tx(symbol, start_date, end_date, adjust):
            return tx_df

    monkeypatch.setitem(sys.modules, "akshare", MixedAk)
    monkeypatch.setattr(dl.time, "sleep", lambda s: None)
    df = dl.get_daily_bars("600519")
    assert not df.empty
    assert list(df.columns) == dl.BAR_COLUMNS_EN
    assert df.iloc[-1]["volume_lots"] == 39808.0
    assert pd.isna(df.iloc[-1]["turnover_rate"])


def test_first_fetch_uses_bounded_start_date(tmp_path, monkeypatch):
    """首拉不得从 1990 年开始——限制在约 550 个自然日内以加速全市场建缓存。"""
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)
    fetched = []

    class FakeAk:
        @staticmethod
        def stock_zh_a_hist(symbol, period, start_date, end_date, adjust):
            fetched.append(start_date)
            return _akshare_fixture()

    monkeypatch.setitem(sys.modules, "akshare", FakeAk)
    dl.get_daily_bars("600519")
    assert fetched, "应发生首拉"
    assert fetched[0] >= "20250501"  # 2026-12-01 往前 550 天 ≈ 2025-05-30
    assert fetched[0] != "19900101"


def test_bars_source_tx_skips_eastmoney(tmp_path, monkeypatch):
    """source='tx' 时不得调用东财接口。"""
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)
    tx_df = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-12-01"]),
            "open": [101.0],
            "close": [102.0],
            "high": [102.5],
            "low": [100.5],
            "amount": [39808.0],
        }
    )

    class TxOnlyAk:
        @staticmethod
        def stock_zh_a_hist(**kwargs):
            raise AssertionError("不应调用东财")

        @staticmethod
        def stock_zh_a_hist_tx(symbol, start_date, end_date, adjust):
            assert symbol == "sh600519"
            return tx_df

    monkeypatch.setitem(sys.modules, "akshare", TxOnlyAk)
    monkeypatch.setattr(dl.time, "sleep", lambda s: None)
    df = dl.get_daily_bars("600519", source="tx")
    assert len(df) == 1
