"""宏观日历 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ashare_economic_calendar as aec


def test_cli_generates_report(tmp_path):
    out = tmp_path / "reports"
    rc = aec.main(["--from", "2026-12-01", "--to", "2026-12-31", "--output-dir", str(out)])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_econ_calendar_*.json")).read_text(encoding="utf-8"))
    assert payload["window"]["from"] == "2026-12-01"
    assert any(e["name"] == "官方PMI" for e in payload["events"])
    md = next(out.glob("ashare_econ_calendar_*.md")).read_text(encoding="utf-8")
    assert "官方PMI" in md and "2026-12-31" in md


def test_cli_empty_range(tmp_path):
    out = tmp_path / "reports"
    rc = aec.main(["--from", "2026-12-31", "--to", "2026-12-01", "--output-dir", str(out)])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_econ_calendar_*.json")).read_text(encoding="utf-8"))
    assert payload["events"] == []
