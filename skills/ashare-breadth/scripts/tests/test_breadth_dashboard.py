"""宽度看板 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import breadth_dashboard as bd


def _write(path: Path, closes):
    n = len(closes)
    pd.DataFrame(
        {
            "date": pd.date_range("2025-12-01", periods=n),
            "close": closes,
        }
    ).to_csv(path, index=False)


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "breadth"
    fix.mkdir()
    _write(fix / "600001.csv", list(10 * np.exp(np.linspace(0, 0.5, 260))))
    _write(fix / "600002.csv", list(10 * np.exp(np.linspace(0, 0.3, 260))))
    _write(fix / "600003.csv", list(10 * np.exp(np.linspace(0, 0.1, 260))))
    _write(fix / "600004.csv", list(10 * np.exp(np.linspace(0, -0.4, 260))))
    return fix


def test_fixture_breadth(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = bd.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_breadth_*.json")).read_text(encoding="utf-8"))
    assert payload["count"] == 4
    assert payload["pct_above_ma50"] == 75.0
    assert payload["pct_above_ma200"] == 75.0
    assert payload["new_highs"] == 3
    assert payload["new_lows"] == 1
    assert payload["level"] in ("STRONG", "NEUTRAL", "WEAK", "PANIC")
    md = next(out.glob("ashare_breadth_*.md")).read_text(encoding="utf-8")
    assert "市场宽度" in md


def test_gate_crosscheck(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"level": "CAUTION", "position_cap_pct": 60}), encoding="utf-8")
    rc = bd.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--gate-file", str(gate)])
    assert rc == 0
    md = next(out.glob("ashare_breadth_*.md")).read_text(encoding="utf-8")
    assert "CAUTION" in md
