"""逆向闸门 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_contrarian_gate as bcg

EVENT_IDX = 40


def _fixture(tmp_path: Path) -> tuple[Path, Path]:
    fix = tmp_path / "gate"
    (fix / "bars").mkdir(parents=True)
    dates = pd.date_range("2026-09-01", periods=70)
    closes = list(np.linspace(13, 13.5, 40)) + list(np.linspace(13.5, 11.5, 30))
    closes2 = list(np.linspace(13, 13.5, 40)) + list(np.linspace(13.5, 15.0, 30))
    for code, cls in (("600001", closes), ("600002", closes2)):
        pd.DataFrame(
            {
                "date": dates,
                "open": cls,
                "high": [c * 1.01 for c in cls],
                "low": [c * 0.99 for c in cls],
                "close": cls,
                "volume_lots": [100000] * len(cls),
            }
        ).to_csv(fix / "bars" / f"{code}.csv", index=False)
    event_date = str(dates[EVENT_IDX].date())
    failures = {
        "candidates": [
            {
                "code": "600001",
                "name": "走弱确认",
                "grade": "A",
                "total": 80,
                "event_date": event_date,
            },
            {
                "code": "600002",
                "name": "创新高",
                "grade": "A",
                "total": 80,
                "event_date": event_date,
            },
        ]
    }
    inp = tmp_path / "failures.json"
    inp.write_text(json.dumps(failures), encoding="utf-8")
    return fix, inp


def test_gate_ready_and_reject(tmp_path):
    fix, inp = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = bcg.main(["--fixture-dir", str(fix), "--input", str(inp), "--output-dir", str(out)])
    assert rc == 0
    payload = json.loads(
        next(out.glob("ashare_contrarian_gate_*.json")).read_text(encoding="utf-8")
    )
    by_code = {c["code"]: c for c in payload["candidates"]}
    assert by_code["600001"]["setup_status"] == "READY"
    assert by_code["600002"]["setup_status"] == "REJECT"
    md = next(out.glob("ashare_contrarian_gate_*.md")).read_text(encoding="utf-8")
    assert "READY" in md and "走弱确认" in md
