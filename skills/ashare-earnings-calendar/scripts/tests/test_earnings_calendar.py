"""财报日历 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import earnings_calendar as ec


def _fixture(tmp_path: Path) -> Path:
    path = tmp_path / "disclosure.csv"
    pd.DataFrame(
        {
            "股票代码": ["000001", "000002", "600000"],
            "股票简称": ["平安银行", "万科A", "浦发银行"],
            "首次预约": ["2026-03-21", "2026-03-21", "2026-04-02"],
            "初次变更": [None, None, None],
            "二次变更": [None, None, None],
            "三次变更": [None, None, None],
            "实际披露": [None, None, None],
        }
    ).to_csv(path, index=False)
    return path


def test_fixture_window(tmp_path):
    csv = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = ec.main(
        [
            "--fixture-file",
            str(csv),
            "--period-label",
            "2025年报",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
            "--output-dir",
            str(out),
        ]
    )
    assert rc == 0
    payload = json.loads(
        next(out.glob("ashare_earnings_calendar_*.json")).read_text(encoding="utf-8")
    )
    assert list(payload["days"].keys()) == ["2026-03-21"]
    assert len(payload["days"]["2026-03-21"]) == 2
    md = next(out.glob("ashare_earnings_calendar_*.md")).read_text(encoding="utf-8")
    assert "2026-03-21" in md and "平安银行" in md


def test_empty_window(tmp_path):
    csv = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = ec.main(
        [
            "--fixture-file",
            str(csv),
            "--period-label",
            "2025年报",
            "--from",
            "2026-05-01",
            "--to",
            "2026-05-31",
            "--output-dir",
            str(out),
        ]
    )
    assert rc == 0
    payload = json.loads(
        next(out.glob("ashare_earnings_calendar_*.json")).read_text(encoding="utf-8")
    )
    assert payload["days"] == {}
