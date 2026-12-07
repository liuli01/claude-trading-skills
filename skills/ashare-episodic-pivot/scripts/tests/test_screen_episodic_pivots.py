"""EP 筛选 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import screen_episodic_pivots as sep


def _write_bars(path: Path, event: bool):
    n = 24
    closes = [10.0] * 24
    opens = [10.0] * 24
    vols = [100000] * 24
    if event:
        opens[20] = 10.4
        closes[20] = 10.6
        vols[20] = 300000
        closes[21:] = [10.55] * 3
        opens[21:] = [10.6] * 3
    df = pd.DataFrame(
        {
            "date": pd.date_range("2026-10-01", periods=n),
            "open": opens,
            "high": [max(c, o) * 1.01 for c, o in zip(closes, opens)],
            "low": [min(c, o) * 0.99 for c, o in zip(closes, opens)],
            "close": closes,
            "volume_lots": vols,
        }
    )
    df.to_csv(path, index=False)


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "ep"
    fix.mkdir()
    _write_bars(fix / "600001.csv", event=True)
    _write_bars(fix / "600002.csv", event=False)
    pd.DataFrame({"code": ["600001", "600002"], "name": ["事件突破", "平淡无奇"]}).to_csv(
        fix / "meta.csv", index=False
    )
    return fix


def test_fixture_finds_ep(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = sep.main(
        [
            "--fixture-dir",
            str(fix),
            "--meta-file",
            str(fix / "meta.csv"),
            "--output-dir",
            str(out),
            "--no-gate",
            "--lookback-days",
            "5",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_ep_*.json")).read_text(encoding="utf-8"))
    codes = [c["code"] for c in payload["candidates"]]
    assert codes == ["600001"]
    one = payload["candidates"][0]
    assert one["grade"] in ("A", "B")
    assert one["gap_pct"] >= 3
    assert one["volume_ratio"] >= 2.5
    md = next(out.glob("ashare_ep_*.md")).read_text(encoding="utf-8")
    assert "事件突破" in md


def test_gate_header(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"level": "CAUTION", "position_cap_pct": 60}), encoding="utf-8")
    rc = sep.main(
        [
            "--fixture-dir",
            str(fix),
            "--meta-file",
            str(fix / "meta.csv"),
            "--output-dir",
            str(out),
            "--gate-file",
            str(gate),
            "--lookback-days",
            "5",
        ]
    )
    assert rc == 0
    md = next(out.glob("ashare_ep_*.md")).read_text(encoding="utf-8")
    assert "CAUTION" in md
