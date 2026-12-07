"""CLI 冒烟测试：离线 fixture 模式 + 闸门感知。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import screen_stockbee as ss


def _burst_fixture(tmp_path: Path) -> Path:
    """一只触发 4% 爆发 + 一只触发锤子的离线日线目录。"""
    fix = tmp_path / "bars"
    fix.mkdir()
    # 600001：4% 爆发
    rows = []
    for i in range(30):
        rows.append(
            {
                "date": f"2026-07-{i + 1:02d}",
                "open": 100,
                "close": 100,
                "high": 100.5,
                "low": 99.5,
                "volume_lots": 60000,
                "amount": 6e7,
            }
        )
    rows.append(
        {
            "date": "2026-07-31",
            "open": 100,
            "close": 105,
            "high": 105.5,
            "low": 99.5,
            "volume_lots": 120000,
            "amount": 1.5e8,
        }
    )
    pd.DataFrame(rows).to_csv(fix / "600001.csv", index=False)
    # 600002：锤子（高点 120 回撤到 100 附近）
    rows = []
    for i in range(29):
        rows.append(
            {
                "date": f"2026-08-{i % 28 + 1:02d}",
                "open": 100,
                "close": 100,
                "high": 100.5,
                "low": 99.5,
                "volume_lots": 60000,
                "amount": None,
            }
        )
    rows.append(
        {
            "date": "2026-08-30",
            "open": 100,
            "close": 118,
            "high": 120.0,
            "low": 99.5,
            "volume_lots": 150000,
            "amount": None,
        }
    )
    for i in range(15):
        rows.append(
            {
                "date": f"2026-09-{i + 1:02d}",
                "open": 112 - i,
                "close": 112 - i * 0.8,
                "high": 112.5 - i,
                "low": 100.0,
                "volume_lots": 60000,
                "amount": None,
            }
        )
    rows.append(
        {
            "date": "2026-09-16",
            "open": 99.0,
            "close": 101.0,
            "high": 101.5,
            "low": 95.0,
            "volume_lots": 60000,
            "amount": None,
        }
    )
    pd.DataFrame(rows).to_csv(fix / "600002.csv", index=False)
    return fix


def _write_gate(tmp_path: Path, level="NORMAL", cap=100) -> Path:
    p = tmp_path / "gate.json"
    p.write_text(
        json.dumps(
            {"date": "2026-12-02", "level": level, "position_cap_pct": cap}, ensure_ascii=False
        ),
        encoding="utf-8",
    )
    return p


def test_fixture_mode_produces_both_signals(tmp_path):
    fix = _burst_fixture(tmp_path)
    out = tmp_path / "reports"
    rc = ss.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    report = next(out.glob("ashare_stockbee_*.md"))
    text = report.read_text(encoding="utf-8")
    assert "动量爆发" in text
    assert "衰竭锤子" in text
    payload = json.loads(next(out.glob("ashare_stockbee_*.json")).read_text(encoding="utf-8"))
    kinds = {s["signal"] for s in payload["signals"]}
    assert kinds == {"momentum_burst", "exhaustion_hammer"}


def test_gate_severe_downgrades_signals(tmp_path):
    fix = _burst_fixture(tmp_path)
    gate = _write_gate(tmp_path, level="SEVERE", cap=0)
    out = tmp_path / "reports"
    rc = ss.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--gate-file", str(gate)])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_stockbee_*.json")).read_text(encoding="utf-8"))
    assert payload["gate"]["level"] == "SEVERE"
    assert all(s.get("downgraded") for s in payload["signals"])


def test_gate_high_marks_warning(tmp_path):
    fix = _burst_fixture(tmp_path)
    gate = _write_gate(tmp_path, level="HIGH", cap=30)
    out = tmp_path / "reports"
    rc = ss.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--gate-file", str(gate)])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_stockbee_*.json")).read_text(encoding="utf-8"))
    assert payload["gate"]["level"] == "HIGH"
    assert all(s.get("warning") for s in payload["signals"])
    assert not any(s.get("downgraded") for s in payload["signals"])


# ── 信号日期与价格日期错位修复（审计遗留 bug）──

def test_price_comes_from_signal_bar_not_snapshot(tmp_path):
    """price/change_pct 必须与信号同一根 K 线（bar 收盘），不能用快照时基。"""
    fix = _burst_fixture(tmp_path)
    out = tmp_path / "reports"
    rc = ss.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_stockbee_*.json")).read_text(encoding="utf-8"))
    burst = next(s for s in payload["signals"] if s["signal"] == "momentum_burst")
    # 600001 信号日 2026-07-31 收盘 105（前收 100）
    assert burst["date"] == "2026-07-31"
    assert burst["price"] == 105.0
    assert burst["change_pct"] == 5.0


def test_report_shows_signal_date_and_stale_note(tmp_path):
    """报告表格显示信号日期；信号日非报告日时标注“非当日”。"""
    fix = _burst_fixture(tmp_path)
    out = tmp_path / "reports"
    rc = ss.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--no-gate"])
    assert rc == 0
    text = next(out.glob("ashare_stockbee_*.md")).read_text(encoding="utf-8")
    assert "信号日期" in text
    assert "2026-07-31" in text  # 信号日期出现在表中
    assert "非当日" in text  # fixture 日期必早于运行日 →  stale 标注
