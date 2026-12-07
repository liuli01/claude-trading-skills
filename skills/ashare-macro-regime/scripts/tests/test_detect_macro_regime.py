"""宏观 Regime CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detect_macro_regime as dmr


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "macro"
    fix.mkdir()
    dates = pd.date_range("2024-01-02", periods=260)
    pd.DataFrame(
        {
            "date": dates,
            "close": list(np.linspace(10, 14, 260)),
            "amount": list(np.linspace(1e8, 2e8, 260)),
        }
    ).to_csv(fix / "csi300.csv", index=False)
    pd.DataFrame({"date": dates, "close": list(np.linspace(10, 30, 260))}).to_csv(
        fix / "csi1000.csv", index=False
    )
    pd.DataFrame({"date": dates, "close": list(np.linspace(10, 32, 260))}).to_csv(
        fix / "chinext.csv", index=False
    )
    pd.DataFrame(
        {
            "日期": dates,
            "中国国债收益率2年": list(np.linspace(2.4, 2.0, 260)),
            "中国国债收益率10年": list(np.linspace(3.5, 1.5, 260)),
        }
    ).to_csv(fix / "yields.csv", index=False)
    return fix


def test_fixture_risk_on(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = dmr.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_macro_regime_*.json")).read_text(encoding="utf-8"))
    assert payload["regime"] == "RISK_ON"
    assert payload["components"]["trend"] == 1
    md = next(out.glob("ashare_macro_regime_*.md")).read_text(encoding="utf-8")
    assert "RISK_ON" in md and "宏观" in md


def test_missing_yields_neutral(tmp_path):
    fix = _fixture(tmp_path)
    (fix / "yields.csv").unlink()
    out = tmp_path / "reports"
    rc = dmr.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_macro_regime_*.json")).read_text(encoding="utf-8"))
    assert payload["components"]["rate"] == 0
    assert payload["components"]["curve"] == 0
