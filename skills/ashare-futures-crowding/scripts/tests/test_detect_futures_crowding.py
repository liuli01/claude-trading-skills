"""期货拥挤度 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detect_futures_crowding as dfc


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "crowd"
    fix.mkdir()
    n = 260
    dates = pd.date_range("2025-11-03", periods=n)
    base = np.linspace(2900, 3000, n)
    pd.DataFrame(
        {
            "date": dates,
            "futures_close": base * 1.01,
            "oi": np.linspace(100000, 300000, n),  # 持仓持续上升到最高
            "spot_close": base,
            "qvix": np.full(n, 15.0),
        }
    ).to_csv(fix / "if.csv", index=False)
    return fix


def test_fixture_crowded_long(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = dfc.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    payload = json.loads(
        next(out.glob("ashare_futures_crowding_*.json")).read_text(encoding="utf-8")
    )
    row = payload["contracts"][0]
    assert row["contract"] == "IF"
    assert row["signal"] == "CROWDED_LONG"
    assert row["oi_percentile"] >= 80
    assert abs(row["basis_pct"] - 1.0) < 0.1
    md = next(out.glob("ashare_futures_crowding_*.md")).read_text(encoding="utf-8")
    assert "CROWDED_LONG" in md
