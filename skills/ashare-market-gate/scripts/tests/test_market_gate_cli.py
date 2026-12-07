"""CLI 冒烟测试：--fixture 离线模式生成报告与状态文件。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import market_gate as mg
from models import INDICES


def _make_fixture_dir(tmp_path: Path) -> Path:
    """为三个指数各生成一份合成日线 CSV（阴跌+若干派发日）。"""
    fix = tmp_path / "fixture"
    fix.mkdir()
    for cfg in INDICES:
        rows = []
        price = 100.0
        for i in range(80):
            if i in (70, 74, 78):
                price *= 0.99
                vol = 2000.0
            else:
                price *= 1.0005
                vol = 900.0
            rows.append(
                {
                    "date": f"2026-{(i // 25) + 9:02d}-{(i % 25) + 1:02d}",
                    "open": price,
                    "close": price,
                    "high": price * 1.001,
                    "low": price * 0.999,
                    "volume": vol,
                }
            )
        pd.DataFrame(rows).to_csv(fix / f"{cfg.symbol}.csv", index=False)
    return fix


def test_cli_fixture_mode(tmp_path):
    fix = _make_fixture_dir(tmp_path)
    out = tmp_path / "reports"
    state = tmp_path / "state" / "market_gate.json"
    rc = mg.main(["--fixture-dir", str(fix), "--output-dir", str(out), "--state-file", str(state)])
    assert rc == 0

    report = list(out.glob("ashare_market_gate_*.md"))
    assert len(report) == 1
    text = report[0].read_text(encoding="utf-8")
    assert "A股市场总闸门" in text
    assert "上证指数" in text

    gate = json.loads(state.read_text(encoding="utf-8"))
    assert gate["level"] in ("NORMAL", "CAUTION", "HIGH", "SEVERE")
    assert gate["position_cap_pct"] in (0, 30, 60, 100)
    assert len(gate["indices"]) == 3
    assert gate["indices"][1]["d25"] == 3  # 创业板 3 个派发日


def test_cli_fixture_missing_file(tmp_path):
    """fixture 缺指数文件 → 该指数 data_error，不崩溃，仍出报告。"""
    fix = _make_fixture_dir(tmp_path)
    (fix / "sh000688.csv").unlink()
    out = tmp_path / "reports"
    rc = mg.main(
        [
            "--fixture-dir",
            str(fix),
            "--output-dir",
            str(out),
            "--state-file",
            str(tmp_path / "s.json"),
        ]
    )
    assert rc == 0
    gate = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    kc = next(i for i in gate["indices"] if i["symbol"] == "sh000688")
    assert kc["data_error"] is not None
