"""闸门合成测试：单指数评估（DD+FTD+MA50+承压）与总闸门构建。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gate_combiner as gc
from models import INDICES, IndexResult

SH = INDICES[0]  # 上证指数，ftd_gain 1.0
CYB = INDICES[1]  # 创业板指，ftd_gain 1.5


def _flat_bars(n=60, close=100.0, vol=1000.0):
    return pd.DataFrame(
        {
            "date": [f"2026-03-{i % 28 + 1:02d}" for i in range(n)],
            "open": close,
            "close": close,
            "high": close,
            "low": close,
            "volume": vol,
        }
    )


def _declining_bars_with_dds(n_dds=4):
    """60 根：缓慢阴跌，在 age=21/15/7/1 处布置放量下跌日（d25=4, d15=2, d5=1）。

    注意派发日全部落在 25 日窗口内（age<25），且 d15 恰好 2 个，
    避免触发 d15>=4 的 SEVERE 规则。
    """
    positions = [58, 52, 44, 38] if n_dds <= 4 else [58, 52, 50, 44, 38]
    dd_positions = set(positions[:n_dds])
    rows = []
    price = 100.0
    for i in range(60):
        if i in dd_positions:
            price *= 0.995
            rows.append({"close": price, "volume": 2000.0})
        else:
            rows.append({"close": price, "volume": 900.0})
    return pd.DataFrame(
        {
            "date": [f"2026-04-{i % 28 + 1:02d}" for i in range(60)],
            "open": [r["close"] for r in rows],
            "close": [r["close"] for r in rows],
            "high": [r["close"] for r in rows],
            "low": [r["close"] for r in rows],
            "volume": [r["volume"] for r in rows],
        }
    )


class TestEvaluateIndex:
    def test_flat_market_is_normal(self):
        r = gc.evaluate_index(SH, _flat_bars())
        assert r.risk_level == "NORMAL"
        assert r.d25 == 0
        assert r.below_ma50 is False
        assert r.ftd_state == "NO_SIGNAL"
        assert r.data_error is None

    def test_dd_cluster_raises_risk(self):
        r = gc.evaluate_index(SH, _declining_bars_with_dds(4))
        assert r.d25 == 4
        assert r.risk_level == "CAUTION"  # d25>=3
        assert r.below_ma50 is True  # 阴跌后收盘在 MA50 下方

    def test_insufficient_bars_below_ma50_none(self):
        r = gc.evaluate_index(SH, _flat_bars(n=30))
        assert r.below_ma50 is None

    def test_empty_bars_data_error(self):
        r = gc.evaluate_index(
            SH, pd.DataFrame(columns=["date", "open", "close", "high", "low", "volume"])
        )
        assert r.data_error is not None
        assert r.risk_level == "NORMAL"  # 数据缺失时不夸大风险

    def test_under_pressure_flag(self):
        # 阴跌 + 5 个活跃派发日 → FTD 确认态不存在时 under_pressure 不标记
        r = gc.evaluate_index(SH, _declining_bars_with_dds(5))
        assert r.ftd_detail["under_pressure"] is False  # 无确认上升趋势，谈不上承压


class TestBuildGate:
    def _result(self, cfg, risk, ftd_state="NO_SIGNAL"):
        return IndexResult(
            symbol=cfg.symbol,
            name=cfg.name,
            latest_date="2026-12-01",
            close=100.0,
            d5=0,
            d15=0,
            d25=0,
            below_ma50=None,
            risk_level=risk,
            ftd_state=ftd_state,
            ftd_detail={"role": cfg.role},
        )

    def test_all_normal_cap_100(self):
        gate = gc.build_gate([self._result(c, "NORMAL") for c in INDICES], "2026-12-01")
        assert gate.level == "NORMAL"
        assert gate.position_cap_pct == 100

    def test_severe_cap_0(self):
        rs = [self._result(c, "SEVERE" if c.symbol == "sh000688" else "NORMAL") for c in INDICES]
        gate = gc.build_gate(rs, "2026-12-01")
        assert gate.level == "SEVERE"
        assert gate.position_cap_pct == 0

    def test_ftd_confirmed_adds_note(self):
        rs = [self._result(SH, "NORMAL", "FTD_CONFIRMED")] + [
            self._result(c, "NORMAL") for c in INDICES[1:]
        ]
        rs[0].ftd_detail["ftd_date"] = "2026-11-28"
        gate = gc.build_gate(rs, "2026-12-01")
        assert any("上证指数" in n and "FTD" in n for n in gate.notes)

    def test_data_error_adds_note(self):
        rs = [self._result(c, "NORMAL") for c in INDICES]
        rs[2].data_error = "网络失败"
        gate = gc.build_gate(rs, "2026-12-01")
        assert any("科创50" in n and "数据" in n for n in gate.notes)
