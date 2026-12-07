"""IP 代理池与限流回退测试。"""

import http.client
import os
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/ashare
import proxy_pool as pp


def test_parse_proxy_list_accepts_plain_and_url_forms():
    text = """
    1.2.3.4:8080
    http://5.6.7.8:3128
    socks5://9.9.9.9:1080
    # comment
    invalid-line
    """
    assert pp.parse_proxy_list(text) == [
        "http://1.2.3.4:8080",
        "http://5.6.7.8:3128",
        "socks5://9.9.9.9:1080",
    ]


def test_pool_get_prefers_fast_proxy(tmp_path):
    pool = pp.ProxyPool(state_file=tmp_path / "proxies.json")
    pool.add("http://slow:1", elapsed=2.0)
    pool.add("http://fast:2", elapsed=0.1)

    assert pool.get() == "http://fast:2"


def test_pool_removes_proxy_after_three_failures(tmp_path):
    pool = pp.ProxyPool(state_file=tmp_path / "proxies.json")
    pool.add("http://dead:1", elapsed=0.1)
    pool.add("http://alive:2", elapsed=1.0)

    for _ in range(3):
        pool.report_failure("http://dead:1")

    assert pool.get() == "http://alive:2"
    assert not pool.has("http://dead:1")


def test_pool_persists_state(tmp_path):
    state = tmp_path / "proxies.json"
    pool = pp.ProxyPool(state_file=state)
    pool.add("http://1.1.1.1:80", elapsed=0.5)
    pool.report_failure("http://1.1.1.1:80")

    reloaded = pp.ProxyPool(state_file=state)
    assert reloaded.get() == "http://1.1.1.1:80"
    assert reloaded.fail_count("http://1.1.1.1:80") == 1


def test_env_proxy_sets_and_restores(monkeypatch):
    monkeypatch.delenv("HTTP_PROXY", raising=False)
    monkeypatch.delenv("HTTPS_PROXY", raising=False)
    monkeypatch.setenv("HTTP_PROXY", "http://old:1")

    with pp.env_proxy("http://new:2"):
        assert os.environ["HTTP_PROXY"] == "http://new:2"
        assert os.environ["HTTPS_PROXY"] == "http://new:2"

    assert os.environ["HTTP_PROXY"] == "http://old:1"
    assert "HTTPS_PROXY" not in os.environ


def test_run_with_proxy_retry_uses_proxy_after_direct_failure(tmp_path):
    pool = pp.ProxyPool(state_file=tmp_path / "p.json")
    pool.add("http://proxy:1", elapsed=0.1)
    calls = []

    def call(proxy):
        calls.append(proxy)
        if proxy is None:
            raise ConnectionResetError("Remote end closed connection")
        return "ok"

    assert pp.run_with_proxy_retry(call, pool) == "ok"
    assert calls == [None, "http://proxy:1"]
    assert pool.success_count("http://proxy:1") == 1


def test_run_with_proxy_retry_reraises_without_pool():
    def call(proxy):
        raise ConnectionResetError("Remote end closed connection")

    with pytest.raises(ConnectionResetError):
        pp.run_with_proxy_retry(call, None)


def test_run_with_proxy_retry_does_not_use_proxy_for_unrelated_errors(tmp_path):
    pool = pp.ProxyPool(state_file=tmp_path / "p.json")
    pool.add("http://proxy:1", elapsed=0.1)

    def call(proxy):
        raise ValueError("bad data")

    with pytest.raises(ValueError):
        pp.run_with_proxy_retry(call, pool)


def test_is_rate_limit_error_detects_common_signals():
    assert pp.is_rate_limit_error(ConnectionResetError("Remote end closed connection"))
    assert pp.is_rate_limit_error(TimeoutError("timed out"))
    err = urllib.error.HTTPError("http://x", 429, "Too Many Requests", {}, None)
    assert pp.is_rate_limit_error(err)
    err403 = urllib.error.HTTPError("http://x", 403, "Forbidden", {}, None)
    assert pp.is_rate_limit_error(err403)
    assert not pp.is_rate_limit_error(ValueError("bad data"))


def test_is_rate_limit_error_detects_remote_disconnected():
    exc = http.client.RemoteDisconnected("Remote end closed connection without response")
    assert pp.is_rate_limit_error(exc)


def test_from_env_reads_file(tmp_path, monkeypatch):
    f = tmp_path / "proxies.txt"
    f.write_text("1.2.3.4:8080\n", encoding="utf-8")
    monkeypatch.setenv("ASHARE_PROXY_FILE", str(f))
    monkeypatch.delenv("ASHARE_PROXY_API", raising=False)

    pool = pp.ProxyPool.from_env(state_file=tmp_path / "state.json")

    assert pool is not None and pool.get() == "http://1.2.3.4:8080"


def test_from_env_returns_none_without_config(tmp_path, monkeypatch):
    monkeypatch.delenv("ASHARE_PROXY_FILE", raising=False)
    monkeypatch.delenv("ASHARE_PROXY_API", raising=False)
    monkeypatch.setattr(pp, "DEFAULT_PROXY_FILE", tmp_path / "missing.txt")

    assert pp.ProxyPool.from_env(state_file=tmp_path / "state.json") is None


# ── 数据链路接入 ───────────────────────────────────────────────


def _bars_df():
    import pandas as pd

    return pd.DataFrame(
        {
            "日期": ["2026-12-02"],
            "开盘": [10.0],
            "收盘": [10.5],
            "最高": [10.6],
            "最低": [9.9],
            "成交量": [1000.0],
            "成交额": [1000.0],
            "振幅": [1.0],
            "涨跌幅": [1.0],
            "换手率": [1.0],
        }
    )


def test_fetch_bars_em_retries_via_proxy_on_rate_limit(tmp_path, monkeypatch):
    import data_layer as dl

    pool = pp.ProxyPool(state_file=tmp_path / "p.json")
    pool.add("http://proxy:1", elapsed=0.1)
    monkeypatch.setattr(dl, "get_proxy_pool", lambda: pool)
    monkeypatch.setattr(dl.time, "sleep", lambda _s: None)
    seen = []

    class FakeAk:
        @staticmethod
        def stock_zh_a_hist(**_kwargs):
            seen.append(os.environ.get("HTTP_PROXY"))
            if os.environ.get("HTTP_PROXY"):
                return _bars_df()
            raise ConnectionResetError("Remote end closed connection")

    df = dl._fetch_bars_em(FakeAk, "600519", "20261201", "20261202")

    assert list(df["date"].dt.strftime("%Y-%m-%d")) == ["2026-12-02"]
    assert seen[-1] == "http://proxy:1"
    assert "HTTP_PROXY" not in os.environ
    assert pool.success_count("http://proxy:1") == 1


def test_fetch_bars_em_without_pool_keeps_direct_behavior(monkeypatch):
    import data_layer as dl

    monkeypatch.setattr(dl, "get_proxy_pool", lambda: None)
    monkeypatch.setattr(dl.time, "sleep", lambda _s: None)

    class FakeAk:
        @staticmethod
        def stock_zh_a_hist(**_kwargs):
            raise ConnectionResetError("Remote end closed connection")

    with pytest.raises(ConnectionResetError):
        dl._fetch_bars_em(FakeAk, "600519", "20261201", "20261202")


def test_fetch_snapshot_retries_batch_via_proxy(tmp_path, monkeypatch):
    import data_layer as dl

    pool = pp.ProxyPool(state_file=tmp_path / "p.json")
    pool.add("http://proxy:1")
    monkeypatch.setattr(dl, "get_proxy_pool", lambda: pool)
    monkeypatch.setattr(dl.time, "sleep", lambda _s: None)
    monkeypatch.setattr(dl.tq, "TENCENT_QUOTE_URL", "https://qt.gtimg.cn/q={symbols}")

    def fake_http_get(url, timeout, proxy=None):
        if not proxy:
            raise ConnectionResetError("Remote end closed connection")
        return b"v_sh600519~1~x"

    monkeypatch.setattr(dl.tq, "http_get", fake_http_get)
    monkeypatch.setattr(dl.tq, "parse_tencent_response", lambda _t: ([{"symbol": "sh600519"}], []))

    df = dl._fetch_snapshot(["sh600519"], pause=0)

    assert list(df["symbol"]) == ["sh600519"]
    assert pool.success_count("http://proxy:1") == 1
