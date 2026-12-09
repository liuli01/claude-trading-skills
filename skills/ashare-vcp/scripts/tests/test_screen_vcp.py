"""VCP 筛选 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import screen_vcp as sv


def _vcp_series():
    base = list(np.linspace(10, 20, 200))
    zig = (
        list(np.linspace(20, 18.4, 5))
        + list(np.linspace(18.4, 19.8, 5))
        + list(np.linspace(19.8, 18.9, 4))
        + list(np.linspace(18.9, 19.6, 4))
        + list(np.linspace(19.6, 19.2, 3))
        + list(np.linspace(19.2, 19.5, 3))
    )
    closes = base + zig
    n = len(closes)
    opens = [closes[0]] + closes[:-1]
    vols = [100000] * (n - 24) + [90000] * 6 + [75000] * 6 + [55000] * 6 + [40000] * 6
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-02", periods=n),
            "open": opens,
            "high": [max(c, o) * 1.005 for c, o in zip(closes, opens)],
            "low": [min(c, o) * 0.995 for c, o in zip(closes, opens)],
            "close": closes,
            "volume_lots": vols[:n],
        }
    )


def _near_miss_series():
    """趋势向上但最近收缩未收窄（3% → 8%）→ 进入近失列表。"""
    base = list(np.linspace(10, 20, 200))
    zig = (
        list(np.linspace(20, 19.4, 4))
        + list(np.linspace(19.4, 19.9, 4))
        + list(np.linspace(19.9, 18.3, 6))
        + list(np.linspace(18.3, 19.7, 6))
    )
    closes = base + zig
    n = len(closes)
    opens = [closes[0]] + closes[:-1]
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-01-02", periods=n),
            "open": opens,
            "high": [max(c, o) * 1.005 for c, o in zip(closes, opens)],
            "low": [min(c, o) * 0.995 for c, o in zip(closes, opens)],
            "close": closes,
            "volume_lots": [100000] * n,
        }
    )


def _write(path: Path, df: pd.DataFrame):
    df.to_csv(path, index=False)


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "vcp"
    (fix / "bars").mkdir(parents=True)
    _write(fix / "bars" / "600001.csv", _vcp_series())
    _write(fix / "bars" / "600003.csv", _near_miss_series())
    down = _vcp_series()
    down[["open", "high", "low", "close"]] = down[["open", "high", "low", "close"]][::-1].values
    _write(fix / "bars" / "600002.csv", down)
    _write(
        fix / "bars" / "_benchmark.csv",
        pd.DataFrame({"close": list(np.linspace(10, 10.5, 200)) + [10.5] * 24}),
    )
    # 额外两只用于拉开 RS 分位（3 只时只有第 1 名能过 RS≥70）
    _write(fix / "bars" / "600004.csv", pd.DataFrame({"close": [10.0] * 220}))
    _write(fix / "bars" / "600005.csv", pd.DataFrame({"close": list(np.linspace(10, 15, 220))}))
    pd.DataFrame(
        {
            "code": ["600001", "600002", "600003", "600004", "600005"],
            "name": ["收缩股", "下跌股", "近失股", "横盘股", "温和股"],
            "float_mv_yi": [80.0, 70.0, 75.0, 60.0, 65.0],
        }
    ).to_csv(fix / "snapshot.csv", index=False)
    return fix


def test_fixture_detects_vcp(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = sv.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--no-gate",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_vcp_*.json")).read_text(encoding="utf-8"))
    codes = [c["code"] for c in payload["candidates"]]
    assert "600001" in codes
    top = next(c for c in payload["candidates"] if c["code"] == "600001")
    assert top["trend_ok"] is True
    assert top["contraction_count"] >= 2
    assert top["total"] >= 55
    assert "600002" not in codes  # 趋势模板不通过
    md = next(out.glob("ashare_vcp_*.md")).read_text(encoding="utf-8")
    assert "VCP" in md and "收缩股" in md
    # 趋势通过但收缩不成立的股票进入近失列表（便于复盘）
    assert "near_misses" in payload
    assert any(n["code"] == "600003" for n in payload["near_misses"])
    assert "近失" in md


def test_prefilter_by_trend_returns_only_template_passers():
    """趋势模板前置：通过的入选，不通过的排除，与流动性排序无关。

    回归测试（2026-12-09）：低换手趋势票（老百姓类）曾被"先按成交额
    截断再跑模板"的顺序漏掉；前置后趋势模板成为第一过滤条件。
    """
    up = np.linspace(10, 20, 250)  # c>MA50>MA150>MA200、MA200 上行、贴近新高
    down = np.linspace(20, 10, 250)  # 下降趋势
    price_data = {
        "600001": ("趋势股", up, None),
        "600002": ("下跌股", down, None),
    }
    rs_pcts = {"600001": 80.0, "600002": 90.0}  # 下跌股 RS 更高也不该入选
    passed = sv.prefilter_by_trend(price_data, rs_pcts)
    assert passed == ["600001"]


def test_gate_header(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"level": "CAUTION", "position_cap_pct": 60}), encoding="utf-8")
    rc = sv.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--gate-file", str(gate)])
    assert rc == 0
    md = next(out.glob("ashare_vcp_*.md")).read_text(encoding="utf-8")
    assert "CAUTION" in md


def test_analyze_stock_marks_extended():
    closes = np.concatenate([np.full(230, 100.0), np.linspace(100, 200, 20)])
    bars = pd.DataFrame(
        {
            "date": pd.date_range("2025-01-01", periods=len(closes)),
            "open": closes,
            "high": closes * 1.005,
            "low": closes * 0.995,
            "close": closes,
            "volume_lots": [100000] * len(closes),
        }
    )

    result = sv.analyze_stock("600009", "垂直股", closes, bars, 90.0)

    assert result["trend_ok"] is True
    assert result["extended"] is True
    assert result["grade"] == "EXT"


def test_analyze_stock_adjusts_pivot_on_ex_rights():
    bars = _vcp_series()
    closes = bars["close"].to_numpy(float)
    base = sv.analyze_stock("600001", "收缩股", closes, bars, 90.0)
    adjusted = sv.analyze_stock(
        "600001",
        "收缩股",
        closes,
        bars,
        90.0,
        prev_close=closes[-1] * 0.98,
        live_price=closes[-1] * 0.98,
    )

    assert base["pivot"] is not None
    assert adjusted["pivot"] == pytest.approx(round(base["pivot"] * 0.98, 2))
    assert adjusted["ex_rights_factor"] == pytest.approx(0.98, abs=0.001)
