"""复盘监控 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import review_holdings as rh


def _div_rows(specs):
    return pd.DataFrame(
        {
            "公告日期": [s[0] for s in specs],
            "送股": [0] * len(specs),
            "转增": [0] * len(specs),
            "派息": [s[1] for s in specs],
            "进度": ["实施"] * len(specs),
            "除权除息日": [s[3] for s in specs],
            "股权登记日": [s[3] for s in specs],
            "红股上市日": [None] * len(specs),
        }
    )


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "review"
    (fix / "divs").mkdir(parents=True)
    specs = {
        "600001": [("2023-05-01", 5.0), ("2024-05-01", 6.0), ("2025-05-01", 6.0)],  # OK
        "600002": [("2023-05-01", 6.0), ("2024-05-01", 6.0), ("2025-05-01", 4.0)],  # 砍息
        "600003": [("2023-05-01", 6.0), ("2024-05-01", 6.0), ("2025-05-01", 6.0)],  # ROE 低
        "600004": [("2023-05-01", 6.0), ("2024-05-01", 6.0), ("2025-05-01", 6.0)],  # 破位
        "600005": [("2023-05-01", 2.0), ("2024-05-01", 2.0), ("2025-05-01", 2.0)],  # 收益率低
    }
    for code, rows in specs.items():
        _div_rows([(d, v, "实施", d) for d, v in rows]).to_csv(
            fix / "divs" / f"{code}.csv", index=False
        )
    snap = [
        ("600001", "健康股", 12.0),
        ("600002", "砍息股", 12.0),
        ("600003", "低ROE股", 12.0),
        ("600004", "破位股", 10.0),
        ("600005", "低收益率股", 20.0),
    ]
    pd.DataFrame(snap, columns=["code", "name", "price"]).to_csv(fix / "snapshot.csv", index=False)
    fund = [
        ("600001", 15.0, 1.2),
        ("600002", 12.0, 1.0),
        ("600003", 7.0, 1.0),
        ("600004", 12.0, 1.0),
        ("600005", 12.0, 1.0),
    ]
    pd.DataFrame(fund, columns=["股票代码", "净资产收益率", "每股收益"]).to_csv(
        fix / "fundamentals.csv", index=False
    )
    holdings = [
        ("600001", "健康股", 12.0, 13.33),
        ("600002", "砍息股", 12.0, 13.33),
        ("600003", "低ROE股", 12.0, 13.33),
        ("600004", "破位股", 10.0, 13.33),
        ("600005", "低收益率股", 20.0, 21.0),
    ]
    pd.DataFrame(holdings, columns=["code", "name", "cost", "buy_price"]).to_csv(
        fix / "holdings.csv", index=False
    )
    return fix


def test_fixture_triggers(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = rh.main(
        [
            "--fixture-dir",
            str(fix),
            "--holdings",
            str(fix / "holdings.csv"),
            "--yield-floor",
            "3.0",
            "--output-dir",
            str(out),
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_kanchi_review_*.json")).read_text(encoding="utf-8"))
    by_code = {c["code"]: c for c in payload["queue"]}
    assert by_code["600001"]["severity"] == "OK"
    assert by_code["600002"]["severity"] == "REVIEW"
    assert by_code["600003"]["severity"] == "REVIEW"
    assert by_code["600004"]["severity"] == "REVIEW"
    assert by_code["600005"]["severity"] == "WARN"
    md = next(out.glob("ashare_kanchi_review_*.md")).read_text(encoding="utf-8")
    assert "砍息股" in md and "REVIEW" in md


def test_input_from_sop_json(tmp_path):
    fix = _fixture(tmp_path)
    sop = tmp_path / "sop.json"
    sop.write_text(
        json.dumps({"candidates": [{"code": "600001", "name": "健康股", "buy_price": 13.33}]}),
        encoding="utf-8",
    )
    out = tmp_path / "reports"
    rc = rh.main(
        [
            "--fixture-dir",
            str(fix),
            "--input",
            str(sop),
            "--yield-floor",
            "3.0",
            "--output-dir",
            str(out),
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_kanchi_review_*.json")).read_text(encoding="utf-8"))
    assert [c["code"] for c in payload["queue"]] == ["600001"]
