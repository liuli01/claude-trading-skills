"""涨停研究 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import study_movers as sm


def _write_bars(path: Path, jump_pct: float):
    # 30 根日线：第 6 根（索引 5）跳涨 jump_pct，其余 +0.2%
    closes = [10.0]
    for i in range(1, 30):
        mult = 1 + jump_pct if i == 5 else 1.002
        closes.append(round(closes[-1] * mult, 3))
    df = pd.DataFrame(
        {
            "date": pd.date_range("2026-09-01", periods=30),
            "open": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "close": closes,
            "volume_lots": [100000] * 30,
        }
    )
    df.to_csv(path, index=False)


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "movers"
    fix.mkdir()
    _write_bars(fix / "600001.csv", 0.10)
    _write_bars(fix / "300001.csv", 0.20)
    pd.DataFrame(
        {
            "code": ["600001", "300001"],
            "name": ["主板股", "创业股"],
            "float_mv_yi": [60.0, 40.0],
        }
    ).to_csv(fix / "meta.csv", index=False)
    return fix


def test_fixture_study_groups(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = sm.main(
        [
            "--fixture-dir",
            str(fix),
            "--meta-file",
            str(fix / "meta.csv"),
            "--output-dir",
            str(out),
            "--no-gate",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_movers_*.json")).read_text(encoding="utf-8"))
    assert payload["by_board"]["10cm"]["count"] == 1
    assert payload["by_board"]["20cm"]["count"] == 1
    assert payload["events"][0]["next_day_gain"] is not None
    md = next(out.glob("ashare_movers_*.md")).read_text(encoding="utf-8")
    assert "涨停" in md and "10cm" in md and "20cm" in md


def test_gate_header(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"level": "HIGH", "position_cap_pct": 30}), encoding="utf-8")
    rc = sm.main(
        [
            "--fixture-dir",
            str(fix),
            "--meta-file",
            str(fix / "meta.csv"),
            "--output-dir",
            str(out),
            "--gate-file",
            str(gate),
        ]
    )
    assert rc == 0
    md = next(out.glob("ashare_movers_*.md")).read_text(encoding="utf-8")
    assert "HIGH" in md
