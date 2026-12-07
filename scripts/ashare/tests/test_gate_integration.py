"""闸门状态消费测试：screen_momentum 报告头 + watch_positions 变化警报。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import screen_momentum as sm
import watch_positions as wp


def _write_gate(tmp_path: Path, level="CAUTION", date="2026-12-02", cap=60) -> Path:
    p = tmp_path / "market_gate.json"
    p.write_text(
        json.dumps(
            {"date": date, "level": level, "position_cap_pct": cap, "indices": []},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return p


class TestLoadGate:
    def test_missing_file_returns_none(self, tmp_path):
        assert sm.load_gate(tmp_path / "nope.json") is None

    def test_broken_json_returns_none(self, tmp_path):
        p = tmp_path / "market_gate.json"
        p.write_text("{broken", encoding="utf-8")
        assert sm.load_gate(p) is None

    def test_valid_gate(self, tmp_path):
        p = _write_gate(tmp_path)
        g = sm.load_gate(p)
        assert g["level"] == "CAUTION"


class TestGateHeader:
    def test_no_gate_hint(self):
        lines = sm.gate_header(None, "2026-12-02")
        assert any("未运行" in line for line in lines)

    def test_stale_gate_warns(self, tmp_path):
        g = sm.load_gate(_write_gate(tmp_path, date="2026-11-28"))
        lines = sm.gate_header(g, "2026-12-02")
        assert any("过期" in line and "2026-11-28" in line for line in lines)

    def test_fresh_caution(self, tmp_path):
        g = sm.load_gate(_write_gate(tmp_path, level="CAUTION", cap=60))
        lines = sm.gate_header(g, "2026-12-02")
        assert any("CAUTION" in line and "60%" in line for line in lines)
        assert not any("降级" in line for line in lines)

    def test_high_risk_downgrade_warning(self, tmp_path):
        g = sm.load_gate(_write_gate(tmp_path, level="SEVERE", cap=0))
        lines = sm.gate_header(g, "2026-12-02")
        assert any("降级" in line or "禁止" in line for line in lines)


class TestWatchGateAlert:
    def test_first_seen_no_alert(self, tmp_path):
        p = _write_gate(tmp_path, level="NORMAL")
        msg = wp.gate_change_alert(p, {})
        assert msg is None  # 首次记录不报警，只建立基线

    def test_level_change_alerts(self, tmp_path):
        p = _write_gate(tmp_path, level="HIGH", cap=30)
        msg = wp.gate_change_alert(p, {"gate_level": "NORMAL"})
        assert msg is not None
        assert "HIGH" in msg and "30%" in msg

    def test_same_level_no_alert(self, tmp_path):
        p = _write_gate(tmp_path, level="CAUTION")
        assert wp.gate_change_alert(p, {"gate_level": "CAUTION"}) is None

    def test_missing_gate_no_alert(self, tmp_path):
        assert wp.gate_change_alert(tmp_path / "nope.json", {}) is None
