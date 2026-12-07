"""PEAD 筛选 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import screen_pead as sp


def _write_bars(path: Path, closes, start="2026-10-08"):
    n = len(closes)
    opens = [closes[0]] * n
    for i in range(1, n):
        opens[i] = closes[i - 1]
    df = pd.DataFrame(
        {
            "date": pd.date_range(start, periods=n),
            "open": opens,
            "high": [max(c, o) * 1.01 for c, o in zip(closes, opens)],
            "low": [min(c, o) * 0.99 for c, o in zip(closes, opens)],
            "close": closes,
            "volume_lots": [100000] * n,
        }
    )
    df.to_csv(path, index=False)


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "pead"
    (fix / "bars").mkdir(parents=True)
    # 事件在 2026-11-11（索引 34）：反应 +6%，随后回撤不破低点，最终突破
    closes_a = [10.0] * 34 + [10.6, 10.5, 10.48, 10.5, 10.45, 10.55, 10.7, 10.8, 10.85, 10.9]
    _write_bars(fix / "bars" / "600001.csv", closes_a)
    # 反应日仅 +0.2% → 被反应阈值过滤
    closes_b = [10.0] * 34 + [10.02, 10.0, 10.01, 10.0, 10.02, 10.0, 10.01, 10.0, 10.02, 10.0]
    _write_bars(fix / "bars" / "600002.csv", closes_b)
    pd.DataFrame(
        {
            "股票代码": ["600001", "600002"],
            "股票简称": ["强势PEAD", "平淡反应"],
            "每股收益": [1.0, 0.5],
            "净利润-同比增长": [60.0, 25.0],
            "营业总收入-同比增长": [30.0, 10.0],
            "最新公告日期": ["2026-11-10", "2026-11-10"],
        }
    ).to_csv(fix / "fundamentals.csv", index=False)
    pd.DataFrame(
        {
            "code": ["600001", "600002"],
            "name": ["强势PEAD", "平淡反应"],
            "price": [10.9, 10.0],
            "float_mv_yi": [100.0, 80.0],
            "turnover_rate": [3.0, 2.0],
        }
    ).to_csv(fix / "snapshot.csv", index=False)
    return fix


def test_fixture_filters_and_scores(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = sp.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--no-gate",
            "--min-reaction",
            "0.01",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_pead_*.json")).read_text(encoding="utf-8"))
    codes = [c["code"] for c in payload["candidates"]]
    assert codes == ["600001"]
    one = payload["candidates"][0]
    assert one["stage"] == "BREAKOUT"
    assert one["scores"]["surprise"] == 30
    assert one["grade"] in ("A", "B")
    md = next(out.glob("ashare_pead_*.md")).read_text(encoding="utf-8")
    assert "强势PEAD" in md and "BREAKOUT" in md


def test_gate_header(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"level": "CAUTION", "position_cap_pct": 60}), encoding="utf-8")
    rc = sp.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--gate-file",
            str(gate),
            "--min-reaction",
            "0.01",
        ]
    )
    assert rc == 0
    md = next(out.glob("ashare_pead_*.md")).read_text(encoding="utf-8")
    assert "CAUTION" in md
