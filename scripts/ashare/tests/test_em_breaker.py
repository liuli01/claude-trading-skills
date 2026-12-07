"""东财熔断：连续失败达到阈值后，本进程内直接走腾讯源。"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/ashare
import data_layer as dl


@pytest.fixture(autouse=True)
def _reset_breaker():
    dl.reset_em_breaker()
    yield
    dl.reset_em_breaker()


def _df():
    return pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-12-03"]),
            "open": [1.0],
            "close": [1.0],
            "high": [1.0],
            "low": [1.0],
            "amount": [1.0],
        }
    )


def _patch(monkeypatch, em_behavior):
    em_calls, tx_calls = [], []

    def em(_ak, code, _start, _end):
        em_calls.append(code)
        return em_behavior()

    def tx(_ak, code, _start, _end):
        tx_calls.append(code)
        return _df()

    monkeypatch.setattr(dl, "_fetch_bars_em", em)
    monkeypatch.setattr(dl, "_fetch_bars_tx", tx)
    monkeypatch.setitem(sys.modules, "akshare", object())
    return em_calls, tx_calls


def test_breaker_skips_em_after_consecutive_failures(monkeypatch):
    def fail():
        raise ConnectionResetError("Remote end closed connection")

    em_calls, tx_calls = _patch(monkeypatch, fail)

    for _ in range(dl.EM_FAIL_LIMIT):
        dl._fetch_bars("600519", "20261201", "20261203")
    assert len(em_calls) == dl.EM_FAIL_LIMIT
    assert len(tx_calls) == dl.EM_FAIL_LIMIT

    dl._fetch_bars("600519", "20261201", "20261203")

    assert len(em_calls) == dl.EM_FAIL_LIMIT  # 熔断后不再尝试东财
    assert len(tx_calls) == dl.EM_FAIL_LIMIT + 1


def test_breaker_resets_after_em_success(monkeypatch):
    outcomes = [ConnectionResetError("x")] * (dl.EM_FAIL_LIMIT - 1) + [None]

    def behavior():
        outcome = outcomes.pop(0)
        if outcome is not None:
            raise outcome
        return _df()

    em_calls, _tx_calls = _patch(monkeypatch, behavior)

    for _ in range(dl.EM_FAIL_LIMIT):  # 4 次失败 + 1 次成功 → 计数清零
        dl._fetch_bars("600519", "20261201", "20261203")
    assert len(em_calls) == dl.EM_FAIL_LIMIT

    # 失败计数已清零：再失败一次仍应继续尝试东财
    monkeypatch.setattr(
        dl, "_fetch_bars_em", lambda *_a: (_ for _ in ()).throw(ConnectionResetError("x"))
    )
    dl._fetch_bars("600519", "20261201", "20261203")
    assert dl._em_fail_streak == 1


def test_explicit_em_source_ignores_breaker(monkeypatch):
    def fail():
        raise ConnectionResetError("Remote end closed connection")

    em_calls, tx_calls = _patch(monkeypatch, fail)
    dl._em_disabled = True

    with pytest.raises(ConnectionResetError):
        dl._fetch_bars("600519", "20261201", "20261203", source="em")

    assert len(em_calls) == 1
    assert tx_calls == []


def test_explicit_tx_source_never_touches_em(monkeypatch):
    em_calls, tx_calls = _patch(monkeypatch, lambda: _df())

    dl._fetch_bars("600519", "20261201", "20261203", source="tx")

    assert em_calls == []
    assert len(tx_calls) == 1
