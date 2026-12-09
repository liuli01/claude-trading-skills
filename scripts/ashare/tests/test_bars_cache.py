"""日线缓存的盘中保护：收盘前不得把当天半根 K 线写入缓存。"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/ashare
import data_layer as dl


def _bars(dates):
    return pd.DataFrame(
        {
            "date": pd.to_datetime(dates),
            "open": [1.0] * len(dates),
            "close": [1.0] * len(dates),
            "high": [1.0] * len(dates),
            "low": [1.0] * len(dates),
            "amount": [1.0] * len(dates),
        }
    )


def _bars_with_closes(dates, closes):
    return pd.DataFrame(
        {
            "date": pd.to_datetime(dates),
            "open": closes,
            "close": closes,
            "high": closes,
            "low": closes,
            "amount": [1.0] * len(dates),
        }
    )


def _dates(df):
    return list(df["date"].dt.strftime("%Y-%m-%d"))


def test_load_cached_bars_reads_without_network(tmp_path, monkeypatch):
    """load_cached_bars 只读缓存文件，无缓存返回 None，不触发网络。"""
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)

    def _boom(*a, **k):  # 若联网则测试失败
        raise AssertionError("load_cached_bars 不应触发网络请求")

    monkeypatch.setattr(dl, "_fetch_bars", _boom)
    assert dl.load_cached_bars("600001") is None
    _bars_with_closes(["2026-12-07", "2026-12-08"], [10.0, 11.0]).to_csv(
        tmp_path / "600001.csv", index=False
    )
    bars = dl.load_cached_bars("600001")
    assert bars is not None and len(bars) == 2
    assert list(bars["close"]) == [10.0, 11.0]


def test_update_bars_cache_skips_fresh_cache(tmp_path, monkeypatch):
    """缓存已到目标日期的票：不联网、不 sleep（全市场刷新的性能前提）。"""
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)
    monkeypatch.setattr(dl, "_today", lambda: "20261209")
    monkeypatch.setattr(dl, "_session_complete", lambda: False)  # 盘中：目标日期=昨天 12-08
    _bars(["2026-12-07", "2026-12-08"]).to_csv(tmp_path / "600001.csv", index=False)

    def _boom(*a, **k):
        raise AssertionError("缓存已新鲜的票不应联网")

    monkeypatch.setattr(dl, "_fetch_bars", _boom)
    monkeypatch.setattr(dl.time, "sleep", lambda s: (_ for _ in ()).throw(AssertionError("不应 sleep")))
    result = dl.update_bars_cache(["600001"])
    assert result == {"ok": 1, "failed": []}


def test_intraday_run_does_not_persist_today_bar(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)
    monkeypatch.setattr(dl, "_today", lambda: "20261203")
    monkeypatch.setattr(dl, "_session_complete", lambda: False)
    monkeypatch.setattr(
        dl,
        "_fetch_bars",
        lambda code, start, end, source="auto": _bars(["2026-12-02", "2026-12-03"]),
    )

    df = dl.get_daily_bars("600519")

    assert _dates(df) == ["2026-12-02"]
    assert _dates(pd.read_csv(tmp_path / "600519.csv", parse_dates=["date"])) == ["2026-12-02"]


def test_intraday_run_ignores_stale_today_bar_in_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)
    monkeypatch.setattr(dl, "_today", lambda: "20261203")
    monkeypatch.setattr(dl, "_session_complete", lambda: False)
    _bars(["2026-12-02", "2026-12-03"]).to_csv(tmp_path / "600519.csv", index=False)
    monkeypatch.setattr(
        dl, "_fetch_bars", lambda code, start, end, source="auto": _bars(["2026-12-03"])
    )

    df = dl.get_daily_bars("600519")

    assert _dates(df) == ["2026-12-02"]
    # 污染行也应从缓存文件里清掉，避免次日拼接时残留
    assert _dates(pd.read_csv(tmp_path / "600519.csv", parse_dates=["date"])) == ["2026-12-02"]


def test_after_close_run_persists_today_bar(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)
    monkeypatch.setattr(dl, "_today", lambda: "20261203")
    monkeypatch.setattr(dl, "_session_complete", lambda: True)
    monkeypatch.setattr(
        dl,
        "_fetch_bars",
        lambda code, start, end, source="auto": _bars(["2026-12-02", "2026-12-03"]),
    )

    df = dl.get_daily_bars("600519")

    assert _dates(df) == ["2026-12-02", "2026-12-03"]
    assert _dates(pd.read_csv(tmp_path / "600519.csv", parse_dates=["date"])) == [
        "2026-12-02",
        "2026-12-03",
    ]


def test_intraday_fetch_stops_at_yesterday(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)
    monkeypatch.setattr(dl, "_today", lambda: "20261203")
    monkeypatch.setattr(dl, "_session_complete", lambda: False)
    calls = []

    def fake_fetch(code, start, end, source="auto"):
        calls.append(end)
        return _bars(["2026-12-02"])

    monkeypatch.setattr(dl, "_fetch_bars", fake_fetch)

    df = dl.get_daily_bars("600519")

    assert calls == ["20261202"]
    assert _dates(df) == ["2026-12-02"]


def test_intraday_skips_fetch_when_cache_ends_yesterday(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)
    monkeypatch.setattr(dl, "_today", lambda: "20261203")
    monkeypatch.setattr(dl, "_session_complete", lambda: False)
    _bars(["2026-12-02"]).to_csv(tmp_path / "600519.csv", index=False)
    monkeypatch.setattr(
        dl, "_fetch_bars", lambda *a, **k: pytest.fail("盘中缓存已到昨日，不应再请求网络")
    )

    df = dl.get_daily_bars("600519")

    assert _dates(df) == ["2026-12-02"]


def test_basis_change_triggers_full_refetch(tmp_path, monkeypatch):
    """除权导致复权口径变化时，重叠区收盘对不上 → 全量重拉，避免缓存断层。"""
    monkeypatch.setattr(dl, "BARS_DIR", tmp_path)
    monkeypatch.setattr(dl, "_today", lambda: "20261203")
    monkeypatch.setattr(dl, "_session_complete", lambda: True)
    _bars_with_closes(["2026-12-01", "2026-12-02"], [100.0, 100.0]).to_csv(
        tmp_path / "600519.csv", index=False
    )
    calls = []

    def fake_fetch(code, start, end, source="auto"):
        calls.append(start)
        if len(calls) == 1:  # 重叠窗口：12/2 变成新口径 98
            return _bars_with_closes(["2026-12-02", "2026-12-03"], [98.0, 98.0])
        # 全量重拉：整段历史都是新口径
        return _bars_with_closes(
            ["2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03"], [98.0] * 4
        )

    monkeypatch.setattr(dl, "_fetch_bars", fake_fetch)

    df = dl.get_daily_bars("600519")

    assert len(calls) == 2
    assert list(df["close"]) == [98.0] * 4
    cached = pd.read_csv(tmp_path / "600519.csv", parse_dates=["date"])
    assert list(cached["close"]) == [98.0] * 4
    assert not (cached["close"] == 100.0).any()
