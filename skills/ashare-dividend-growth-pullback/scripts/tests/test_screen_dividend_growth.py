"""红利成长回调 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import screen_dividend_growth as sdg


def _div_rows(specs):
    return pd.DataFrame(
        {
            "公告日期": [s[0] for s in specs],
            "送股": [0] * len(specs),
            "转增": [0] * len(specs),
            "派息": [s[1] for s in specs],
            "进度": [s[2] for s in specs],
            "除权除息日": [s[3] for s in specs],
            "股权登记日": [s[3] for s in specs],
            "红股上市日": [None] * len(specs),
        }
    )


def _bars(path: Path, closes):
    n = len(closes)
    opens = [closes[0]] + closes[:-1]
    pd.DataFrame(
        {
            "date": pd.date_range("2026-08-01", periods=n),
            "open": opens,
            "high": [max(c, o) * 1.01 for c, o in zip(closes, opens)],
            "low": [min(c, o) * 0.99 for c, o in zip(closes, opens)],
            "close": closes,
            "volume_lots": [100000] * n,
        }
    ).to_csv(path, index=False)


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "dg"
    (fix / "divs").mkdir(parents=True)
    (fix / "bars").mkdir()
    # 600001：分红 CAGR ≈20%，价格 20 → 股息率 3.95%，回调（RSI 低）
    _div_rows(
        [
            ("2023-05-01", 5.5, "实施", "2023-05-10"),
            ("2024-05-01", 6.6, "实施", "2024-05-10"),
            ("2025-05-01", 7.9, "实施", "2025-05-10"),
        ]
    ).to_csv(fix / "divs" / "600001.csv", index=False)
    _bars(fix / "bars" / "600001.csv", list(np.linspace(25, 20, 40)))
    # 600002：分红不增长，价格强势（RSI 高）→ 被过滤
    _div_rows(
        [
            ("2023-05-01", 5.0, "实施", "2023-05-10"),
            ("2025-05-01", 5.0, "实施", "2025-05-10"),
        ]
    ).to_csv(fix / "divs" / "600002.csv", index=False)
    _bars(fix / "bars" / "600002.csv", list(np.linspace(10, 15, 40)))
    pd.DataFrame(
        {
            "code": ["600001", "600002"],
            "name": ["成长回调", "强势不涨息"],
            "price": [20.0, 15.0],
            "float_mv_yi": [100.0, 90.0],
        }
    ).to_csv(fix / "snapshot.csv", index=False)
    return fix


def test_fixture_filters_and_scores(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = sdg.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_div_growth_*.json")).read_text(encoding="utf-8"))
    codes = [c["code"] for c in payload["candidates"]]
    assert codes == ["600001"]
    one = payload["candidates"][0]
    assert one["growth_pct"] >= 10
    assert one["yield_pct"] >= 1.5
    assert one["rsi"] <= 45
    assert one["grade"] in ("A", "B")
    md = next(out.glob("ashare_div_growth_*.md")).read_text(encoding="utf-8")
    assert "成长回调" in md


def test_gate_header(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"level": "CAUTION", "position_cap_pct": 60}), encoding="utf-8")
    rc = sdg.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--gate-file", str(gate)])
    assert rc == 0
    md = next(out.glob("ashare_div_growth_*.md")).read_text(encoding="utf-8")
    assert "CAUTION" in md
