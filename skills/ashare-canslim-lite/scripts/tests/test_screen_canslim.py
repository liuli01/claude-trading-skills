"""CANSLIM-lite CLI fixture 端到端测试（TDD red）。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import screen_canslim as sc


def _yjbb(codes, names, yoy):
    return pd.DataFrame(
        {
            "股票代码": codes,
            "股票简称": names,
            "每股收益": [1.0] * len(codes),
            "净利润-同比增长": yoy,
            "营业总收入-同比增长": [10.0] * len(codes),
            "净资产收益率": [12.0] * len(codes),
            "销售毛利率": [30.0] * len(codes),
            "所处行业": ["银行"] * len(codes),
        }
    )


def _bars(closes):
    return pd.DataFrame(
        {
            "date": pd.date_range("2026-05-01", periods=len(closes)),
            "close": closes,
        }
    )


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "canslim"
    (fix / "bars").mkdir(parents=True)
    codes = ["600001", "600002", "600003"]
    _yjbb(codes, ["强势A", "弱势B", "中庸C"], [35.0, -10.0, 18.0]).to_csv(
        fix / "fundamentals.csv", index=False
    )
    _yjbb(codes, ["强势A", "弱势B", "中庸C"], [30.0, -5.0, 20.0]).to_csv(
        fix / "annual.csv", index=False
    )
    pd.DataFrame(
        {
            "code": codes,
            "name": ["强势A", "弱势B", "中庸C"],
            "price": [100.0, 70.0, 90.0],
            "high_52w": [122.0, 100.0, 100.0],
            "turnover_rate": [5.0, 0.5, 3.0],
            "float_mv_yi": [100.0, 80.0, 90.0],
        }
    ).to_csv(fix / "snapshot.csv", index=False)
    # 120 日收盘：A +40%，B -20%，C +8%；基准 +5%
    _bars([100.0] + [140.0] * 120).to_csv(fix / "bars" / "600001.csv", index=False)
    _bars([100.0] + [80.0] * 120).to_csv(fix / "bars" / "600002.csv", index=False)
    _bars([100.0] + [108.0] * 120).to_csv(fix / "bars" / "600003.csv", index=False)
    _bars([100.0] + [105.0] * 120).to_csv(fix / "bars" / "_benchmark.csv", index=False)
    return fix


def test_fixture_run_scores_and_orders(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = sc.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--gate-file",
            str(tmp_path / "no_gate.json"),
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_canslim_*.json")).read_text(encoding="utf-8"))
    cands = payload["candidates"]
    assert [c["code"] for c in cands] == ["600001", "600003", "600002"]
    assert cands[0]["grade"] == "A" and cands[0]["total"] == 90
    assert cands[1]["total"] == 69 and cands[1]["grade"] == "B"
    assert cands[2]["grade"] == "D"
    assert cands[0]["scores"] == {"C": 20, "A": 20, "N": 5, "S": 15, "L": 15, "M": 15}
    md = next(out.glob("ashare_canslim_*.md")).read_text(encoding="utf-8")
    assert "强势A" in md and "I（机构）" in md  # I 维度显式标注未计分


def test_gate_severe_downgrades_and_headers(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"level": "SEVERE", "position_cap_pct": 0}), encoding="utf-8")
    rc = sc.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--gate-file", str(gate)])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_canslim_*.json")).read_text(encoding="utf-8"))
    top = payload["candidates"][0]
    assert top["code"] == "600001"
    assert top["scores"]["M"] == 0
    assert top["grade"] == "B"  # A 降一档
    md = next(out.glob("ashare_canslim_*.md")).read_text(encoding="utf-8")
    assert "SEVERE" in md


def _fixture_with_loser(tmp_path: Path) -> Path:
    """在原 fixture 上加一只"当季盈利但年报亏损"的股票（PE≤0）。"""
    fix = _fixture(tmp_path)
    fund = pd.read_csv(fix / "fundamentals.csv", dtype={"股票代码": str})
    fund = pd.concat(
        [
            fund,
            pd.DataFrame(
                {
                    "股票代码": ["600004"],
                    "股票简称": ["亏损D"],
                    "每股收益": [0.2],
                    "净利润-同比增长": [80.0],
                    "营业总收入-同比增长": [10.0],
                    "净资产收益率": [3.0],
                    "销售毛利率": [20.0],
                    "所处行业": ["软件开发"],
                }
            ),
        ]
    )
    fund.to_csv(fix / "fundamentals.csv", index=False)
    annual = pd.read_csv(fix / "annual.csv", dtype={"股票代码": str})
    annual = pd.concat(
        [
            annual,
            pd.DataFrame(
                {
                    "股票代码": ["600004"],
                    "股票简称": ["亏损D"],
                    "每股收益": [-0.5],
                    "净利润-同比增长": [40.0],
                    "营业总收入-同比增长": [10.0],
                    "净资产收益率": [-2.0],
                    "销售毛利率": [20.0],
                    "所处行业": ["软件开发"],
                }
            ),
        ]
    )
    annual.to_csv(fix / "annual.csv", index=False)
    snap = pd.read_csv(fix / "snapshot.csv", dtype={"code": str})
    snap["pe_ttm"] = [None] * len(snap)
    snap = pd.concat(
        [
            snap,
            pd.DataFrame(
                {
                    "code": ["600004", "600005"],
                    "name": ["亏损D", "年报盈利但TTM亏损E"],
                    "price": [50.0, 60.0],
                    "high_52w": [60.0, 70.0],
                    "turnover_rate": [4.0, 4.0],
                    "float_mv_yi": [100.0, 100.0],
                    "pe_ttm": [-2.0, -3.0],
                }
            ),
        ]
    )
    snap.to_csv(fix / "snapshot.csv", index=False)
    _bars([100.0] + [112.0] * 120).to_csv(fix / "bars" / "600004.csv", index=False)
    # 600005：年报 EPS 为正，但快照 PE_TTM 为负 → 也应按亏损剔除
    fund5 = pd.read_csv(fix / "fundamentals.csv", dtype={"股票代码": str})
    fund5 = pd.concat(
        [
            fund5,
            pd.DataFrame(
                {
                    "股票代码": ["600005"],
                    "股票简称": ["年报盈利但TTM亏损E"],
                    "每股收益": [1.0],
                    "净利润-同比增长": [30.0],
                    "营业总收入-同比增长": [10.0],
                    "净资产收益率": [10.0],
                    "销售毛利率": [20.0],
                    "所处行业": ["软件开发"],
                }
            ),
        ]
    )
    fund5.to_csv(fix / "fundamentals.csv", index=False)
    annual5 = pd.read_csv(fix / "annual.csv", dtype={"股票代码": str})
    annual5 = pd.concat(
        [
            annual5,
            pd.DataFrame(
                {
                    "股票代码": ["600005"],
                    "股票简称": ["年报盈利但TTM亏损E"],
                    "每股收益": [1.0],
                    "净利润-同比增长": [20.0],
                    "营业总收入-同比增长": [10.0],
                    "净资产收益率": [10.0],
                    "销售毛利率": [20.0],
                    "所处行业": ["软件开发"],
                }
            ),
        ]
    )
    annual5.to_csv(fix / "annual.csv", index=False)
    _bars([100.0] + [110.0] * 120).to_csv(fix / "bars" / "600005.csv", index=False)
    return fix


def test_fixture_excludes_loss_makers_by_annual_eps(tmp_path):
    fix = _fixture_with_loser(tmp_path)
    out = tmp_path / "reports"
    rc = sc.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--gate-file",
            str(tmp_path / "no_gate.json"),
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_canslim_*.json")).read_text(encoding="utf-8"))
    codes = [c["code"] for c in payload["candidates"]]
    assert "600004" not in codes and "600005" not in codes
    assert payload["excluded_loss_makers"] == 2
    md = next(out.glob("ashare_canslim_*.md")).read_text(encoding="utf-8")
    assert "剔除亏损" in md


def test_include_loss_makers_flag_keeps_them(tmp_path):
    fix = _fixture_with_loser(tmp_path)
    out = tmp_path / "reports"
    rc = sc.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--gate-file",
            str(tmp_path / "no_gate.json"),
            "--include-loss-makers",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_canslim_*.json")).read_text(encoding="utf-8"))
    codes = [c["code"] for c in payload["candidates"]]
    assert "600004" in codes and "600005" in codes


def test_pe_value_prefers_snapshot_pe_ttm():
    assert sc.pe_value({"eps": 1.0}, {"eps": 2.0}, {"price": 20.0, "pe_ttm": 60.0}) == 60.0
    assert sc.pe_value({"eps": 1.0}, {"eps": 2.0}, {"price": 20.0, "pe_ttm": -5.0}) == -5.0
    # 快照没有 PE_TTM 时退回年报/当期 EPS
    assert sc.pe_value({"eps": 1.0}, {"eps": 2.0}, {"price": 20.0, "pe_ttm": None}) == 10.0


def _fixture_with_expensive(tmp_path: Path) -> Path:
    """在原 fixture 上加一只"盈利但 PE_TTM 极高"的股票。"""
    fix = _fixture(tmp_path)
    fund = pd.read_csv(fix / "fundamentals.csv", dtype={"股票代码": str})
    fund = pd.concat(
        [
            fund,
            pd.DataFrame(
                {
                    "股票代码": ["600006"],
                    "股票简称": ["高估值F"],
                    "每股收益": [0.01],
                    "净利润-同比增长": [114.0],
                    "营业总收入-同比增长": [10.0],
                    "净资产收益率": [1.0],
                    "销售毛利率": [20.0],
                    "所处行业": ["软件开发"],
                }
            ),
        ]
    )
    fund.to_csv(fix / "fundamentals.csv", index=False)
    annual = pd.read_csv(fix / "annual.csv", dtype={"股票代码": str})
    annual = pd.concat(
        [
            annual,
            pd.DataFrame(
                {
                    "股票代码": ["600006"],
                    "股票简称": ["高估值F"],
                    "每股收益": [0.01],
                    "净利润-同比增长": [110.0],
                    "营业总收入-同比增长": [10.0],
                    "净资产收益率": [1.0],
                    "销售毛利率": [20.0],
                    "所处行业": ["软件开发"],
                }
            ),
        ]
    )
    annual.to_csv(fix / "annual.csv", index=False)
    snap = pd.read_csv(fix / "snapshot.csv", dtype={"code": str})
    snap["pe_ttm"] = [None] * len(snap)
    snap = pd.concat(
        [
            snap,
            pd.DataFrame(
                {
                    "code": ["600006"],
                    "name": ["高估值F"],
                    "price": [50.0],
                    "high_52w": [50.0],
                    "turnover_rate": [4.0],
                    "float_mv_yi": [100.0],
                    "pe_ttm": [6340.0],
                }
            ),
        ]
    )
    snap.to_csv(fix / "snapshot.csv", index=False)
    _bars([100.0] + [120.0] * 120).to_csv(fix / "bars" / "600006.csv", index=False)
    return fix


def test_max_pe_excludes_expensive_by_default(tmp_path):
    fix = _fixture_with_expensive(tmp_path)
    out = tmp_path / "reports"
    rc = sc.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--gate-file",
            str(tmp_path / "no_gate.json"),
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_canslim_*.json")).read_text(encoding="utf-8"))
    assert "600006" not in [c["code"] for c in payload["candidates"]]
    assert payload["excluded_high_pe"] == 1
    assert payload["excluded_loss_makers"] == 0
    md = next(out.glob("ashare_canslim_*.md")).read_text(encoding="utf-8")
    assert "PE > 300" in md


def test_max_pe_zero_disables_cap(tmp_path):
    fix = _fixture_with_expensive(tmp_path)
    out = tmp_path / "reports"
    rc = sc.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--gate-file",
            str(tmp_path / "no_gate.json"),
            "--max-pe",
            "0",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_canslim_*.json")).read_text(encoding="utf-8"))
    assert "600006" in [c["code"] for c in payload["candidates"]]
    assert payload["excluded_high_pe"] == 0


def test_pe_from_annual_uses_annual_eps_then_current_eps():
    assert sc.pe_from_annual({"eps": 1.0}, {"eps": 2.0}, 20.0) == 10.0
    assert sc.pe_from_annual({"eps": 1.0}, {"eps": -2.0}, 20.0) == -10.0
    # 年报缺失/为 0 时退回当期 EPS
    assert sc.pe_from_annual({"eps": 1.0}, {}, 20.0) == 20.0
    assert sc.pe_from_annual({"eps": 1.0}, {"eps": 0}, 20.0) == 20.0
    # 两处都没有盈利数据 → 无法判断
    assert sc.pe_from_annual({}, {}, 20.0) is None
    assert sc.pe_from_annual({"eps": 1.0}, {}, None) is None


def test_codes_filter(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = sc.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--no-gate",
            "--codes",
            "600001",
            "600003",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_canslim_*.json")).read_text(encoding="utf-8"))
    assert [c["code"] for c in payload["candidates"]] == ["600001", "600003"]
