"""报告生成测试：中文 markdown 与 JSON 结构。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gate_combiner as gc
import report_generator as rg
from models import INDICES, DDRecord, IndexResult


def _gate():
    results = []
    for cfg in INDICES:
        results.append(
            IndexResult(
                symbol=cfg.symbol,
                name=cfg.name,
                latest_date="2026-12-01",
                close=3653.22,
                d5=1,
                d15=2,
                d25=3,
                below_ma50=False,
                risk_level="CAUTION",
                ftd_state="FTD_WINDOW",
                ftd_detail={
                    "role": cfg.role,
                    "rally_day": 5,
                    "ftd_date": None,
                    "correction_depth_pct": -4.2,
                    "under_pressure": False,
                    "ftd_gain_pct": cfg.ftd_gain_pct,
                },
                dd_records=[
                    DDRecord(
                        date="2026-11-28",
                        close=3600.0,
                        pct_change=-0.8,
                        volume=2000.0,
                        prev_volume=1000.0,
                        age_sessions=2,
                    )
                ],
            )
        )
    return gc.build_gate(results, "2026-12-01")


def test_markdown_contains_gate_header():
    md = rg.render_markdown(_gate())
    assert "A股市场总闸门" in md
    assert "2026-12-01" in md
    assert "CAUTION" in md
    assert "60%" in md  # 仓位上限


def test_markdown_lists_each_index():
    md = rg.render_markdown(_gate())
    for name in ("上证指数", "创业板指", "科创50"):
        assert name in md
    assert "d5/d15/d25" in md or "5/15/25" in md
    assert "FTD 窗口" in md or "FTD_WINDOW" in md


def test_markdown_lists_active_dds():
    md = rg.render_markdown(_gate())
    assert "2026-11-28" in md  # 活跃派发日明细


def test_json_roundtrip():
    d = rg.to_json_dict(_gate())
    json.dumps(d, ensure_ascii=False)  # 必须可序列化
    assert d["level"] == "CAUTION"
    assert d["position_cap_pct"] == 60
    assert len(d["indices"]) == 3
    assert d["indices"][0]["symbol"] == "sh000001"
    assert d["indices"][0]["dd_active"][0]["date"] == "2026-11-28"
