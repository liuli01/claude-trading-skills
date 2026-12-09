"""动量指标测试：连涨/连跌计数 + 乖离MA20（TDD 先行）。

图谱验证结论（上证36年）：
- 连涨≥5日 → 后5日 +3.22%/77%/t=4.96（动量确认，继续涨）
- 连跌≥5日 → 后5日 +0.12%/47%（不反弹）
- 乖离MA20 ≥+8% → 后5日 +3.21%/65%/t=4.68（超买继续涨，不卖）
- 乖离MA20 ≤-8% → 后5日 +1.16%/52%/t=1.98（极端超卖弱反弹）

这些指标加进闸门报告的各指数状态行，作为辅助信号。
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gate_combiner as gc
from models import INDICES, IndexResult

SH = INDICES[0]


def _bars(closes, vols=None):
    n = len(closes)
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=n, freq="D"),
            "open": closes,
            "close": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "volume": vols or [1000.0] * n,
        }
    )


def test_up_streak_5_days():
    # 连涨5日：收盘逐日递增
    closes = [100.0] * 25 + [100, 101, 102, 103, 104, 105]
    r = gc.evaluate_index(SH, _bars(closes))
    assert r.momentum["up_streak"] == 5
    assert r.momentum["down_streak"] == 0


def test_down_streak_4_days():
    # 连跌4日
    closes = [100.0] * 25 + [105, 104, 103, 102, 101]
    r = gc.evaluate_index(SH, _bars(closes))
    assert r.momentum["down_streak"] == 4
    assert r.momentum["up_streak"] == 0


def test_streak_zero_on_flat():
    # 平盘（涨跌=0）不计数
    closes = [100.0] * 30
    r = gc.evaluate_index(SH, _bars(closes))
    assert r.momentum["up_streak"] == 0
    assert r.momentum["down_streak"] == 0


def test_deviation_from_ma20():
    # 前20日均价100，末日收盘108 → 乖离约+7.6%（MA20含末根，100.4）
    closes = [100.0] * 21 + [108.0]
    r = gc.evaluate_index(SH, _bars(closes))
    assert r.momentum["deviation_pct"] is not None
    assert r.momentum["deviation_pct"] > 7.0  # 明确为正且显著


def test_deviation_negative():
    closes = [100.0] * 21 + [92.0]
    r = gc.evaluate_index(SH, _bars(closes))
    assert r.momentum["deviation_pct"] is not None
    assert r.momentum["deviation_pct"] < -7.0  # 明确为负且显著


def test_momentum_none_on_insufficient_data():
    r = gc.evaluate_index(SH, _bars([100.0, 101.0]))
    assert r.momentum["deviation_pct"] is None
    assert r.momentum["up_streak"] == 1  # 连涨仍可算


def test_momentum_field_exists():
    closes = [100.0] * 30
    r = gc.evaluate_index(SH, _bars(closes))
    assert "momentum" in r.__dict__ or hasattr(r, "momentum")
    for key in ("up_streak", "down_streak", "deviation_pct"):
        assert key in r.momentum


def test_build_gate_momentum_note_on_strong_streak():
    """连涨≥5日应在备注里提示动量确认。"""
    closes = [100.0] * 25 + [100, 101, 102, 103, 104, 105]
    r = gc.evaluate_index(SH, _bars(closes))
    gate = gc.build_gate([r] + [gc.evaluate_index(c, _bars([100.0] * 30)) for c in INDICES[1:]], "2026-12-01")
    assert any("连涨" in n and "动量" in n for n in gate.notes)


def test_build_gate_overbought_note():
    """乖离≥+8%应在备注里提示超买继续涨（非卖出信号）。"""
    # 末日110 → MA20=(100×19+100+110)/20=100.5，乖离=110/100.5-1=9.45% ≥8%
    closes = [100.0] * 21 + [110.0]
    r = gc.evaluate_index(SH, _bars(closes))
    assert r.momentum["deviation_pct"] >= 8.0
    gate = gc.build_gate([r] + [gc.evaluate_index(c, _bars([100.0] * 30)) for c in INDICES[1:]], "2026-12-01")
    assert any("超买" in n for n in gate.notes)
