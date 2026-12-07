"""配对筛选 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import find_pairs as fp


def _write_fixture(tmp_path: Path) -> Path:
    rng = np.random.default_rng(7)
    fix = tmp_path / "bars"
    fix.mkdir()
    n = 200
    base = np.cumsum(rng.normal(0, 0.01, n)) + 5
    dev = np.zeros(n)
    for i in range(1, n):
        dev[i] = 0.7 * dev[i - 1] + rng.normal(0, 0.01)
    series = {
        "600001": np.exp(base),
        "600002": np.exp(0.95 * base + dev),
        "600003": np.exp(np.cumsum(rng.normal(0, 0.01, n)) + 3),
    }
    for code, closes in series.items():
        pd.DataFrame(
            {
                "date": pd.date_range("2026-03-01", periods=n),
                "close": closes,
            }
        ).to_csv(fix / f"{code}.csv", index=False)
    return fix


def test_fixture_screen_finds_pair(tmp_path):
    fix = _write_fixture(tmp_path)
    out = tmp_path / "reports"
    rc = fp.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_pairs_*.json")).read_text(encoding="utf-8"))
    pairs = {(p["a"], p["b"]) for p in payload["pairs"]}
    assert ("600001", "600002") in pairs
    assert ("600001", "600003") not in pairs
    md = next(out.glob("ashare_pairs_*.md")).read_text(encoding="utf-8")
    assert "600001" in md and "半衰期" in md


def test_analyze_single_pair(tmp_path):
    fix = _write_fixture(tmp_path)
    out = tmp_path / "reports"
    rc = fp.main(
        [
            "--fixture-dir",
            str(fix),
            "--analyze",
            "600001",
            "600002",
            "--output-dir",
            str(out),
            "--no-gate",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_pairs_*.json")).read_text(encoding="utf-8"))
    assert payload["mode"] == "analyze"
    one = payload["pairs"][0]
    assert {one["a"], one["b"]} == {"600001", "600002"}
    assert one["cointegrated"] is True
    assert one["signal"] in ("LONG_SPREAD", "SHORT_SPREAD", "NEUTRAL")
