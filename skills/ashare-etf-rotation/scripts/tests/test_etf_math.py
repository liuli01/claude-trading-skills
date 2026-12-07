"""ETF 轮动数学测试（TDD red）。"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import etf_math as em


def test_metrics_from_closes():
    closes = np.concatenate([np.full(60, 10.0), np.full(50, 10.5), np.full(10, 11.0)])
    m = em.metrics(closes)
    assert abs(m["r60"] - 10.0) < 1e-9
    assert m["above_ma50"] is True


def test_classify():
    # LEADING 需要 20 日与 60 日同时为正（反弹不算领涨）
    assert em.classify(r20=5.0, r60=10.0, above_ma20=True, above_ma50=True) == "LEADING"
    assert em.classify(r20=10.0, r60=-15.0, above_ma20=True, above_ma50=True) == "EMERGING"
    assert em.classify(r20=3.0, r60=1.0, above_ma20=True, above_ma50=False) == "EMERGING"
    assert em.classify(r20=-2.0, r60=5.0, above_ma20=False, above_ma50=True) == "FADING"
    assert em.classify(r20=-5.0, r60=-8.0, above_ma20=False, above_ma50=False) == "WEAK"


def test_rotation():
    stats = [
        {"bucket": "offensive", "r20": 5.0},
        {"bucket": "offensive", "r20": 3.0},
        {"bucket": "defensive", "r20": -1.0},
        {"bucket": "defensive", "r20": -2.0},
    ]
    out = em.rotation(stats)
    assert out["regime"] == "RISK_ON"
    assert out["spread"] == 5.5
    neutral = em.rotation(
        [{"bucket": "offensive", "r20": 0.5}, {"bucket": "defensive", "r20": 0.0}]
    )
    assert neutral["regime"] == "NEUTRAL"


def test_rank_by_score():
    rows = [
        {"code": "A", "r20": 10.0, "r60": 20.0, "excess60": 5.0},
        {"code": "B", "r20": 0.0, "r60": 0.0, "excess60": 0.0},
        {"code": "C", "r20": -10.0, "r60": -20.0, "excess60": -5.0},
    ]
    ranked = em.rank(rows)
    assert [r["code"] for r in ranked] == ["A", "B", "C"]
    assert ranked[0]["score"] > ranked[1]["score"] > ranked[2]["score"]
