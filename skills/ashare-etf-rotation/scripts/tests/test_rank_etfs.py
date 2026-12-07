"""ETF 轮动 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rank_etfs as re


def _write(path: Path, closes):
    n = len(closes)
    pd.DataFrame({"date": pd.date_range("2025-11-03", periods=n), "close": closes}).to_csv(
        path, index=False
    )


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "etf"
    (fix / "bars").mkdir(parents=True)
    _write(fix / "bars" / "510300.csv", list(np.full(130, 4.0)))  # 基准
    _write(fix / "bars" / "159915.csv", list(np.linspace(2.0, 3.0, 130)))  # 进攻强
    _write(fix / "bars" / "512480.csv", list(np.linspace(1.0, 1.2, 130)))  # 进攻中
    _write(fix / "bars" / "512800.csv", list(np.linspace(1.0, 0.95, 130)))  # 防御弱
    return fix


def test_fixture_ranking_and_rotation(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = re.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_etf_rotation_*.json")).read_text(encoding="utf-8"))
    ranked = payload["etfs"]
    assert ranked[0]["code"] == "159915"
    assert payload["rotation"]["regime"] == "RISK_ON"
    md = next(out.glob("ashare_etf_rotation_*.md")).read_text(encoding="utf-8")
    assert "159915" in md and "RISK_ON" in md
