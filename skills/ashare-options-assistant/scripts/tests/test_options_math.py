"""期权助手数学测试（TDD red）。"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import options_math as om


def _chain():
    return pd.DataFrame(
        {
            "合约交易代码": [
                "510050C2612M02950",
                "510050P2612M02950",
                "510050C2612M03000",
                "510050P2612M03000",
                "510050C2612M03050",
                "510050P2612M03050",
            ],
            "当前价": [0.0600, 0.0200, 0.0400, 0.0350, 0.0250, 0.0600],
            "行权价": [2.95, 2.95, 3.00, 3.00, 3.05, 3.05],
        }
    )


def test_parse_chain_kind():
    parsed = om.parse_chain(_chain())
    assert set(parsed["kind"]) == {"call", "put"}
    assert len(parsed) == 6


def test_find_atm_by_parity():
    parsed = om.parse_chain(_chain())
    atm = om.atm_straddle(parsed)
    # |call-put| 最小在 3.00（0.005）
    assert atm["strike"] == 3.00
    assert abs(atm["straddle_cost"] - 0.075) < 1e-9
    assert abs(atm["breakeven_up"] - 3.075) < 1e-9
    assert abs(atm["breakeven_down"] - 2.925) < 1e-9
    assert abs(atm["implied_forward"] - 3.005) < 1e-9  # strike + call - put


def test_parse_chain_empty():
    assert om.parse_chain(pd.DataFrame()).empty


def test_qvix_regime_bands():
    assert om.qvix_regime(20) == "LOW"
    assert om.qvix_regime(50) == "NORMAL"
    assert om.qvix_regime(85) == "HIGH"
    assert om.qvix_regime(95) == "EXTREME"


def test_percentile():
    import numpy as np

    values = np.arange(1, 101)
    assert om.percentile(values, 100) == 100.0
    assert om.percentile(values, 50) == 50.0


def test_parse_chain_prefers_code_strike():
    # 行权价列可能错位，合约代码末尾 5 位才是可靠行权价
    df = pd.DataFrame(
        {
            "合约交易代码": ["510050C2612A02800", "510050P2612A02800"],
            "当前价": [0.14, 0.05],
            "行权价": [2.751, 2.898],  # 故意错位
        }
    )
    parsed = om.parse_chain(df)
    assert set(parsed["strike"]) == {2.8}


def test_atm_straddle_duplicate_strikes():
    df = pd.DataFrame(
        {
            "合约交易代码": [
                "510050C2612A03000",
                "510050C2612M03000",
                "510050P2612A03000",
                "510050P2612M03000",
            ],
            "当前价": [0.04, 0.041, 0.035, 0.036],
            "行权价": [3.0] * 4,
        }
    )
    atm = om.atm_straddle(om.parse_chain(df))
    assert atm["strike"] == 3.0
    assert atm["call_price"] > 0 and atm["put_price"] > 0
