"""A股仓位计算测试（TDD red）。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import position_sizer as ps


def test_size_basic_lot():
    r = ps.size_position(entry=20.0, stop=18.8, account=100000, risk_pct=1.0, max_position_pct=100)
    assert r["shares"] == 800
    assert r["shares"] % 100 == 0
    assert r["risk_amount"] == 960.0
    assert r["position_value"] == 16000.0


def test_size_cap():
    r = ps.size_position(entry=100.0, stop=96.0, account=100000, risk_pct=1.0, max_position_pct=10)
    assert r["shares"] == 100
    assert r["capped_by"] == "max_position"


def test_limit_prices_10cm():
    up, down = ps.limit_prices(prev_close=10.03, board_pct=10)
    assert up == 11.03  # 10.03*1.1 = 11.033 → 11.03
    assert down == 9.03


def test_limit_prices_20cm():
    up, down = ps.limit_prices(prev_close=20.0, board_pct=20)
    assert up == 24.0
    assert down == 16.0


def test_cost_estimate_buy_sell():
    buy = ps.cost_estimate(shares=800, price=20.0, side="buy")
    # 佣金 16000*0.00025=4 → 最低 5；过户费 16000*0.00001=0.16
    assert buy["commission"] == 5.0
    assert abs(buy["transfer_fee"] - 0.16) < 1e-9
    assert buy["stamp_duty"] == 0.0
    sell = ps.cost_estimate(shares=800, price=22.0, side="sell")
    assert abs(sell["stamp_duty"] - 8.8) < 1e-9  # 17600*0.0005
    assert sell["total"] > buy["total"]


def test_cli_writes_json(tmp_path):
    out = tmp_path / "reports"
    rc = ps.main(
        [
            "--entry",
            "20",
            "--stop",
            "18.8",
            "--account",
            "100000",
            "--risk-pct",
            "1.0",
            "--max-position-pct",
            "100",
            "--prev-close",
            "19.5",
            "--board-pct",
            "10",
            "--output-dir",
            str(out),
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_position_*.json")).read_text(encoding="utf-8"))
    assert payload["shares"] == 800
    assert payload["limit_up"] == 21.45  # 19.5*1.1
