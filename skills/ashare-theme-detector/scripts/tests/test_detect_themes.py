"""主题检测 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detect_themes as dt


def _write_bars(path: Path, drift: float, n: int = 120):
    closes = 10.0 * np.exp(np.linspace(0, drift, n))
    pd.DataFrame({"date": pd.date_range("2026-06-01", periods=n), "close": closes}).to_csv(
        path, index=False
    )


def _fixture(tmp_path: Path) -> tuple[Path, Path]:
    fix = tmp_path / "bars"
    fix.mkdir()
    for code, drift in [
        ("600001", 0.15),
        ("600002", 0.12),
        ("600003", 0.10),  # 强主题
        ("600011", -0.10),
        ("600012", -0.12),
        ("600013", -0.08),  # 弱主题
    ]:
        _write_bars(fix / f"{code}.csv", drift)
    themes = tmp_path / "themes.yaml"
    themes.write_text(
        "themes:\n"
        "  强势主题:\n"
        "    style: offensive\n"
        "    members:\n"
        "      - {code: '600001', name: 甲}\n"
        "      - {code: '600002', name: 乙}\n"
        "      - {code: '600003', name: 丙}\n"
        "  弱势主题:\n"
        "    style: defensive\n"
        "    members:\n"
        "      - {code: '600011', name: 丁}\n"
        "      - {code: '600012', name: 戊}\n"
        "      - {code: '600013', name: 己}\n",
        encoding="utf-8",
    )
    return fix, themes


def test_fixture_rank_themes(tmp_path):
    fix, themes = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = dt.main(
        [
            "--fixture-dir",
            str(fix),
            "--themes-file",
            str(themes),
            "--output-dir",
            str(out),
            "--no-gate",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_themes_*.json")).read_text(encoding="utf-8"))
    ranked = payload["themes"]
    assert [t["theme"] for t in ranked] == ["强势主题", "弱势主题"]
    assert ranked[0]["signal"] == "LEADING"
    assert ranked[1]["signal"] == "WEAK"
    assert ranked[0]["leaders"][0]["code"] == "600001"  # 20日涨幅最大
    # 风格轮动：进攻 vs 防御
    rot = payload["rotation"]
    assert rot["regime"] == "RISK_ON"
    assert rot["offensive"]["ret_20d_median"] > rot["defensive"]["ret_20d_median"]
    md = next(out.glob("ashare_themes_*.md")).read_text(encoding="utf-8")
    assert "强势主题" in md and "600001" in md
    assert "风格轮动" in md


def test_gate_header_in_report(tmp_path):
    fix, themes = _fixture(tmp_path)
    out = tmp_path / "reports"
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"level": "CAUTION", "position_cap_pct": 60}), encoding="utf-8")
    rc = dt.main(
        [
            "--fixture-dir",
            str(fix),
            "--themes-file",
            str(themes),
            "--output-dir",
            str(out),
            "--gate-file",
            str(gate),
        ]
    )
    assert rc == 0
    md = next(out.glob("ashare_themes_*.md")).read_text(encoding="utf-8")
    assert "CAUTION" in md
