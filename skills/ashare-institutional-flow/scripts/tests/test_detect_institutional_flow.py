"""机构流向 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detect_institutional_flow as dif


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "flow"
    fix.mkdir()
    pd.DataFrame(
        {
            "代码": ["600001", "600002", "600003"],
            "名称": ["强流入", "温和流入", "流出"],
            "收盘价": [10.0, 20.0, 5.0],
            "涨跌幅": [3.0, 1.0, -2.0],
            "买方机构数": [3, 2, 1],
            "卖方机构数": [1, 2, 3],
            "机构买入总额": [5e8, 2e8, 1e8],
            "机构卖出总额": [1e8, 1.5e8, 2e8],
            "机构买入净额": [4e8, 0.5e8, -1e8],
            "市场总成交额": [1.5e10, 6e9, 5e9],
            "机构净买额占总成交额比": [2.67, 0.83, -1.0],
            "换手率": [5.0, 3.0, 2.0],
            "流通市值": [100.0, 80.0, 50.0],
            "上榜原因": ["x", "y", "z"],
            "上榜日期": ["2026-12-01"] * 3,
        }
    ).to_csv(fix / "lhb.csv", index=False)
    pd.DataFrame(
        {
            "证券代码": ["600001", "600002", "600003"],
            "证券简称": ["强流入", "温和流入", "流出"],
            "机构数": [10, 8, 5],
            "机构数变化": [3, 1, -1],
            "持股比例": [5.0, 3.0, 2.0],
            "持股比例增幅": [0.8, 0.6, -0.2],
            "占流通股比例": [5.0, 3.0, 2.0],
            "占流通股比例增幅": [0.8, 0.6, -0.2],
        }
    ).to_csv(fix / "institute.csv", index=False)
    pd.DataFrame(
        {
            "代码": ["600001", "600002", "600003"],
            "名称": ["强流入", "温和流入", "流出"],
            "最新价": [10.0, 20.0, 5.0],
            "股东户数-本次": [10000, 20000, 30000],
            "股东户数-上次": [10638, 21505, 29412],
            "股东户数-增减": [-638, -1505, 588],
            "股东户数-增减比例": [-6.0, -7.0, 2.0],
            "股东户数统计截止日-本次": ["2026-11-30"] * 3,
        }
    ).to_csv(fix / "holders.csv", index=False)
    return fix


def test_fixture_grades(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = dif.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    payload = json.loads(
        next(out.glob("ashare_institutional_flow_*.json")).read_text(encoding="utf-8")
    )
    by_code = {c["code"]: c for c in payload["candidates"]}
    assert by_code["600001"]["grade"] == "STRONG"
    assert by_code["600001"]["score"] == 80.0
    assert by_code["600002"]["grade"] == "NEUTRAL"
    assert by_code["600003"]["grade"] == "WEAK"
    md = next(out.glob("ashare_institutional_flow_*.md")).read_text(encoding="utf-8")
    assert "强流入" in md and "STRONG" in md
