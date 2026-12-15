"""突破计划 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import plan_breakouts as pb


def _vcp_json(tmp_path: Path) -> Path:
    path = tmp_path / "vcp.json"
    path.write_text(
        json.dumps(
            {
                "candidates": [
                    {
                        "code": "600001",
                        "name": "突破股",
                        "grade": "B",
                        "total": 65,
                        "pivot": 20.0,
                        "final_depth_pct": 5.0,
                        "distance_to_pivot_pct": 2.0,
                    },
                    {
                        "code": "600002",
                        "name": "远离股",
                        "grade": "A",
                        "total": 80,
                        "pivot": 50.0,
                        "final_depth_pct": 4.0,
                        "distance_to_pivot_pct": 30.0,
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    return path


def test_plans_near_pivot_only(tmp_path):
    vcp = _vcp_json(tmp_path)
    out = tmp_path / "reports"
    rc = pb.main(
        [
            "--vcp-file",
            str(vcp),
            "--output-dir",
            str(out),
            "--no-gate",
            "--no-global",
            "--account",
            "100000",
            "--risk-pct",
            "1.0",
            "--max-position-pct",
            "20",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_breakout_plans_*.json")).read_text(encoding="utf-8"))
    plans = payload["plans"]
    assert [p["code"] for p in plans] == ["600001"]  # 600002 距买点 30% 不计划
    one = plans[0]
    assert one["shares"] == 800
    assert one["stop"] == 18.8
    md = next(out.glob("ashare_breakout_plans_*.md")).read_text(encoding="utf-8")
    assert "600001" in md and "T+1" in md


def test_gate_cap_zero_blocks(tmp_path):
    vcp = _vcp_json(tmp_path)
    out = tmp_path / "reports"
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"level": "SEVERE", "position_cap_pct": 0}), encoding="utf-8")
    rc = pb.main(
        [
            "--vcp-file",
            str(vcp),
            "--output-dir",
            str(out),
            "--gate-file",
            str(gate),
            "--account",
            "100000",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_breakout_plans_*.json")).read_text(encoding="utf-8"))
    assert payload["plans"][0]["shares"] == 0
    assert payload["gate_level"] == "SEVERE"


def test_extended_candidates_are_skipped(tmp_path):
    vcp = _vcp_json(tmp_path)
    data = json.loads(vcp.read_text(encoding="utf-8"))
    data["candidates"][0]["extended"] = True
    data["candidates"][0]["grade"] = "EXT"
    vcp.write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / "reports"

    rc = pb.main(
        ["--vcp-file", str(vcp), "--output-dir", str(out), "--no-gate", "--account", "100000"]
    )

    assert rc == 0
    payload = json.loads(next(out.glob("ashare_breakout_plans_*.json")).read_text(encoding="utf-8"))
    assert payload["plans"] == []


# ── RISK_ON 过滤接入（回测验证 §5/§8：VCP 只在 RISK_ON 日执行买入）──

def _global_json(tmp_path: Path, signal: str) -> Path:
    path = tmp_path / "global.json"
    path.write_text(
        json.dumps({"date": "20261207", "synthesized": {"signal": signal}}),
        encoding="utf-8",
    )
    return path


def test_global_risk_on_marks_actionable(tmp_path):
    """RISK_ON 日：计划可执行（actionable=True），payload 记录外盘状态。"""
    vcp = _vcp_json(tmp_path)
    out = tmp_path / "reports"
    rc = pb.main([
        "--vcp-file", str(vcp), "--output-dir", str(out), "--no-gate",
        "--global-file", str(_global_json(tmp_path, "RISK_ON")),
    ])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_breakout_plans_*.json")).read_text(encoding="utf-8"))
    assert payload["global_signal"] == "RISK_ON"
    assert payload["plans"][0]["actionable"] is True
    md = next(out.glob("ashare_breakout_plans_*.md")).read_text(encoding="utf-8")
    assert "RISK_ON" in md


def test_global_non_risk_on_marks_watch_only(tmp_path):
    """非 RISK_ON 日：计划标注观望（actionable=False），报告含观望提示。"""
    vcp = _vcp_json(tmp_path)
    out = tmp_path / "reports"
    rc = pb.main([
        "--vcp-file", str(vcp), "--output-dir", str(out), "--no-gate",
        "--global-file", str(_global_json(tmp_path, "CAUTIOUS")),
    ])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_breakout_plans_*.json")).read_text(encoding="utf-8"))
    assert payload["global_signal"] == "CAUTIOUS"
    assert payload["plans"][0]["actionable"] is False
    md = next(out.glob("ashare_breakout_plans_*.md")).read_text(encoding="utf-8")
    assert "观望" in md


def test_global_missing_proceeds_with_unknown(tmp_path):
    """外盘文件缺失：不阻断链路，actionable=None 并给提示。"""
    vcp = _vcp_json(tmp_path)
    out = tmp_path / "reports"
    rc = pb.main([
        "--vcp-file", str(vcp), "--output-dir", str(out), "--no-gate",
        "--global-file", str(tmp_path / "nonexistent.json"),
    ])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_breakout_plans_*.json")).read_text(encoding="utf-8"))
    assert payload["global_signal"] is None
    assert payload["plans"][0]["actionable"] is None


def _vcp_with_industries(tmp_path: Path) -> Path:
    path = tmp_path / "vcp2.json"
    path.write_text(
        json.dumps(
            {
                "candidates": [
                    {"code": "002422", "name": "科伦药业", "grade": "A", "total": 100,
                     "pivot": 45.05, "final_depth_pct": 2.5, "distance_to_pivot_pct": 1.0},
                    {"code": "688981", "name": "中芯国际", "grade": "A", "total": 100,
                     "pivot": 50.0, "final_depth_pct": 3.0, "distance_to_pivot_pct": 1.0},
                    {"code": "603565", "name": "中谷物流", "grade": "A", "total": 85,
                     "pivot": 12.64, "final_depth_pct": 4.75, "distance_to_pivot_pct": 1.0},
                ]
            }
        ),
        encoding="utf-8",
    )
    return path


def _global_file(tmp_path: Path, signal: str) -> Path:
    p = tmp_path / f"global_{signal}.json"
    p.write_text(json.dumps({"synthesized": {"signal": signal}}), encoding="utf-8")
    return p


def test_sell_bias_half_position_all_industries(tmp_path):
    # 2026-12 验证后：SELL_BIAS 由硬否决降级为半仓，全行业保留、可执行
    vcp = _vcp_with_industries(tmp_path)
    g = _global_file(tmp_path, "SELL_BIAS")
    out = tmp_path / "reports"
    rc = pb.main(["--vcp-file", str(vcp), "--output-dir", str(out), "--no-gate",
                  "--global-file", str(g), "--account", "100000", "--risk-pct", "1.0",
                  "--max-position-pct", "20"])
    assert rc == 0
    d0 = __import__("datetime").datetime.now().strftime("%Y%m%d")
    payload = json.loads((out / f"ashare_breakout_plans_{d0}.json").read_text(encoding="utf-8"))
    names = [p["name"] for p in payload["plans"]]
    assert "中芯国际" in names and "科伦药业" in names and "中谷物流" in names
    for p in payload["plans"]:
        assert p["actionable"] is True            # 半仓可执行
        assert "半仓" in " ".join(p["notes"])
        assert p["industry"] in ("医药", "半导体", "其他")


def test_sell_bias_halves_other_industry_shares(tmp_path):
    vcp = _vcp_with_industries(tmp_path)
    out_riskon = tmp_path / "r1"
    out_sell = tmp_path / "r2"
    g_on = _global_file(tmp_path, "RISK_ON")
    g_sell = _global_file(tmp_path, "SELL_BIAS")
    import datetime as _dt
    d = _dt.datetime.now().strftime("%Y%m%d")
    pb.main(["--vcp-file", str(vcp), "--output-dir", str(out_riskon), "--no-gate",
             "--global-file", str(g_on), "--account", "100000", "--risk-pct", "1.0",
             "--max-position-pct", "20"])
    pb.main(["--vcp-file", str(vcp), "--output-dir", str(out_sell), "--no-gate",
             "--global-file", str(g_sell), "--account", "100000", "--risk-pct", "1.0",
             "--max-position-pct", "20"])
    a = json.loads((out_riskon / f"ashare_breakout_plans_{d}.json").read_text(encoding="utf-8"))
    b = json.loads((out_sell / f"ashare_breakout_plans_{d}.json").read_text(encoding="utf-8"))
    def shares(payload, name):
        return next(p["shares"] for p in payload["plans"] if p["name"] == name)
    s_on = shares(a, "中谷物流")
    s_sell = shares(b, "中谷物流")
    assert s_sell <= s_on and (s_sell == 0 or s_sell <= s_on // 2 + 100)
