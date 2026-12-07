"""Kanchi SOP CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_sop_plan as bsp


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


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "kanchi"
    (fix / "divs").mkdir(parents=True)
    (fix / "bars").mkdir()
    # 600001：五步全过（现价 12，历史均价 15 → 历史股息率 4%，买点 13.33）
    _div_rows(
        [
            ("2023-05-01", 5.0, "实施", "2023-05-10"),
            ("2024-05-01", 6.0, "实施", "2024-05-10"),
            ("2025-05-01", 6.0, "实施", "2025-05-10"),
        ]
    ).to_csv(fix / "divs" / "600001.csv", index=False)
    pd.DataFrame({"date": pd.date_range("2024-01-02", periods=400), "close": [15.0] * 400}).to_csv(
        fix / "bars" / "600001.csv", index=False
    )
    # 600002：ROE 8% → REJECT
    _div_rows(
        [
            ("2023-05-01", 5.0, "实施", "2023-05-10"),
            ("2024-05-01", 6.0, "实施", "2024-05-10"),
            ("2025-05-01", 6.0, "实施", "2025-05-10"),
        ]
    ).to_csv(fix / "divs" / "600002.csv", index=False)
    pd.DataFrame({"date": pd.date_range("2024-01-02", periods=400), "close": [15.0] * 400}).to_csv(
        fix / "bars" / "600002.csv", index=False
    )
    pd.DataFrame(
        {
            "code": ["600001", "600002"],
            "name": ["红利优等生", "质量不达标"],
            "price": [12.0, 12.0],
            "pe_ttm": [10.0, 10.0],
            "pb": [1.2, 1.2],
        }
    ).to_csv(fix / "snapshot.csv", index=False)
    pd.DataFrame(
        {
            "股票代码": ["600001", "600002"],
            "股票简称": ["红利优等生", "质量不达标"],
            "每股收益": [1.2, 1.2],
            "净资产收益率": [15.0, 8.0],
            "每股经营现金流量": [1.5, 1.5],
            "净利润-同比增长": [10.0, 5.0],
        }
    ).to_csv(fix / "fundamentals.csv", index=False)
    return fix


def test_fixture_tiers(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = bsp.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_kanchi_sop_*.json")).read_text(encoding="utf-8"))
    by_code = {c["code"]: c for c in payload["candidates"]}
    assert by_code["600001"]["tier"] == "PASS"
    assert by_code["600001"]["buy_price"] == 13.33
    assert by_code["600002"]["tier"] == "REJECT"
    md = next(out.glob("ashare_kanchi_sop_*.md")).read_text(encoding="utf-8")
    assert "红利优等生" in md and "PASS" in md


def test_input_from_dividend_screener(tmp_path):
    fix = _fixture(tmp_path)
    inp = tmp_path / "div.json"
    inp.write_text(
        json.dumps({"candidates": [{"code": "600001", "name": "红利优等生"}]}),
        encoding="utf-8",
    )
    out = tmp_path / "reports"
    rc = bsp.main(
        ["--fixture-dir", str(fix), "--input", str(inp), "--output-dir", str(out), "--no-gate"]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_kanchi_sop_*.json")).read_text(encoding="utf-8"))
    assert [c["code"] for c in payload["candidates"]] == ["600001"]
