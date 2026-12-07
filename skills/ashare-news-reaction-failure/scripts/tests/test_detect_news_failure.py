"""利好不涨 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detect_news_failure as dnf

EVENT_IDX = 76  # 公告 2026-11-15 后的首个交易日


def _bars(closes: list[float], event_open: float) -> pd.DataFrame:
    opens = closes[:]
    opens[EVENT_IDX] = event_open
    dates = pd.date_range("2026-09-01", periods=len(closes))
    return pd.DataFrame(
        {
            "date": dates,
            "open": opens,
            "high": [max(c, o) * 1.005 for c, o in zip(closes, opens)],
            "low": [min(c, o) * 0.995 for c, o in zip(closes, opens)],
            "close": closes,
            "volume_lots": [100000] * len(closes),
        }
    )


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "nf"
    (fix / "bars").mkdir(parents=True)
    # 600001：前 60 日 +30%（拥挤），事件日 +0.7% 跑输基准 +1%，高开低走 → 利好不涨
    closes_a = [10.0] * 16 + list(np.linspace(10, 13, 60))
    prev = closes_a[-1]
    closes_a += [round(prev * 1.007, 3)] * 14
    _bars(closes_a, event_open=round(prev * 1.015, 3)).to_csv(
        fix / "bars" / "600001.csv", index=False
    )
    # 600002：事件日 +3%，跑赢基准 → 不是利好不涨
    closes_b = [10.0] * EVENT_IDX
    closes_b += [10.3] * 14
    _bars(closes_b, event_open=10.4).to_csv(fix / "bars" / "600002.csv", index=False)
    bench = [10.0] * EVENT_IDX + [10.1] * 14
    pd.DataFrame({"date": pd.date_range("2026-09-01", periods=90), "close": bench}).to_csv(
        fix / "benchmark.csv", index=False
    )
    pd.DataFrame(
        {
            "股票代码": ["600001", "600002"],
            "股票简称": ["利好不涨", "利好大涨"],
            "净利润-同比增长": [60.0, 60.0],
            "最新公告日期": ["2026-11-15", "2026-11-15"],
        }
    ).to_csv(fix / "fundamentals.csv", index=False)
    pd.DataFrame({"code": ["600001", "600002"], "name": ["利好不涨", "利好大涨"]}).to_csv(
        fix / "snapshot.csv", index=False
    )
    return fix


def test_fixture_detects_failure(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = dnf.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_news_failure_*.json")).read_text(encoding="utf-8"))
    codes = [c["code"] for c in payload["candidates"]]
    assert codes == ["600001"]
    one = payload["candidates"][0]
    assert one["signal"] == "FAILURE"
    assert one["grade"] == "A"
    md = next(out.glob("ashare_news_failure_*.md")).read_text(encoding="utf-8")
    assert "利好不涨" in md
