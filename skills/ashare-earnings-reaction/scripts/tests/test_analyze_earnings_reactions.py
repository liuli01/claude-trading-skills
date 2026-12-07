"""财报后反应 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import analyze_earnings_reactions as aer


def _bars(path: Path, gap: float):
    # 71 根横盘 10 元（截至 11-10），事件在 11-11
    closes = [10.0] * 71 + [10.0 * (1 + gap) * 1.056] + [11.2] * 4
    opens = [10.0] * 71 + [10.0 * (1 + gap)] + [11.2] * 4
    vols = [100000] * 71 + [300000] + [150000] * 4
    n = len(closes)
    df = pd.DataFrame(
        {
            "date": pd.date_range("2026-09-01", periods=n),
            "open": opens,
            "high": [max(c, o) * 1.01 for c, o in zip(closes, opens)],
            "low": [min(c, o) * 0.99 for c, o in zip(closes, opens)],
            "close": closes,
            "volume_lots": vols,
        }
    )
    df.to_csv(path, index=False)


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "earn"
    (fix / "bars").mkdir(parents=True)
    _bars(fix / "bars" / "600001.csv", gap=0.06)  # 跳空 6%
    _bars(fix / "bars" / "600002.csv", gap=0.005)  # 跳空 0.5% → 被 min-gap 过滤
    pd.DataFrame(
        {
            "股票代码": ["600001", "600002"],
            "股票简称": ["强反应", "弱反应"],
            "净利润-同比增长": [80.0, 75.0],
            "最新公告日期": ["2026-11-10", "2026-11-10"],
        }
    ).to_csv(fix / "fundamentals.csv", index=False)
    pd.DataFrame(
        {
            "code": ["600001", "600002"],
            "name": ["强反应", "弱反应"],
            "float_mv_yi": [100.0, 90.0],
        }
    ).to_csv(fix / "snapshot.csv", index=False)
    return fix


def test_fixture_scores_and_filters(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = aer.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--no-gate",
            "--min-gap",
            "2.0",
            "--lookback-days",
            "3650",
        ]
    )
    assert rc == 0
    payload = json.loads(
        next(out.glob("ashare_earnings_reaction_*.json")).read_text(encoding="utf-8")
    )
    codes = [c["code"] for c in payload["candidates"]]
    assert codes == ["600001"]
    one = payload["candidates"][0]
    assert one["gap_pct"] > 5
    assert one["grade"] in ("A", "B")
    assert one["earnings_yoy"] == 80.0
    md = next(out.glob("ashare_earnings_reaction_*.md")).read_text(encoding="utf-8")
    assert "强反应" in md


def test_gate_header(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"level": "CAUTION", "position_cap_pct": 60}), encoding="utf-8")
    rc = aer.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--gate-file",
            str(gate),
            "--min-gap",
            "2.0",
            "--lookback-days",
            "3650",
        ]
    )
    assert rc == 0
    md = next(out.glob("ashare_earnings_reaction_*.md")).read_text(encoding="utf-8")
    assert "CAUTION" in md
