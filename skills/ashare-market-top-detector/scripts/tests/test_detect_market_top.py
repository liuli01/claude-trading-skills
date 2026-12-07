"""顶部检测 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detect_market_top as dmt


def _write_inputs(tmp_path: Path) -> dict[str, Path]:
    gate = tmp_path / "gate.json"
    gate.write_text(
        json.dumps(
            {
                "level": "SEVERE",
                "position_cap_pct": 0,
                "indices": [{"symbol": "sh000001", "d25": 6}, {"symbol": "sz399006", "d25": 3}],
            }
        ),
        encoding="utf-8",
    )
    breadth = tmp_path / "breadth.json"
    breadth.write_text(json.dumps({"score": 20, "level": "PANIC"}), encoding="utf-8")
    themes = tmp_path / "themes.json"
    themes.write_text(json.dumps({"rotation": {"regime": "RISK_OFF"}}), encoding="utf-8")
    return {"gate": gate, "breadth": breadth, "themes": themes}


def test_inputs_produce_extreme(tmp_path):
    paths = _write_inputs(tmp_path)
    out = tmp_path / "reports"
    rc = dmt.main(
        [
            "--gate-file",
            str(paths["gate"]),
            "--breadth-file",
            str(paths["breadth"]),
            "--themes-file",
            str(paths["themes"]),
            "--output-dir",
            str(out),
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_market_top_*.json")).read_text(encoding="utf-8"))
    assert payload["level"] == "EXTREME"
    assert payload["score"] >= 75
    assert payload["components"]["distribution"] == 20
    md = next(out.glob("ashare_market_top_*.md")).read_text(encoding="utf-8")
    assert "EXTREME" in md and "不新开仓" in md


def test_missing_inputs_degrade(tmp_path):
    out = tmp_path / "reports"
    rc = dmt.main(
        [
            "--gate-file",
            str(tmp_path / "nope-gate.json"),
            "--breadth-file",
            str(tmp_path / "nope-breadth.json"),
            "--themes-file",
            str(tmp_path / "nope-themes.json"),
            "--output-dir",
            str(out),
        ]
    )
    assert rc == 1  # 没有任何输入时不输出伪结论
