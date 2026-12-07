"""外盘信号 CLI 测试（TDD red）：--fixture-dir 离线模式。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import global_signal as gs


def _make_fixture_dir(tmp_path: Path) -> Path:
    """为美股三大指数 + 日韩台各生成一份 CSV（date,close）。"""
    fix = tmp_path / "fixture"
    fix.mkdir()
    # 美股：三指数普跌、科技领跌（纳指跌幅最深）
    us = {
        "DJI": [51156.0, 50760.0],   # -0.77%
        "SPX": [7405.0, 7297.0],     # -1.47%
        "IXIC": [24773.0, 24186.0],  # -2.37%
    }
    for label, closes in us.items():
        rows = [
            {"date": "2026-12-03", "close": closes[0]},
            {"date": "2026-12-04", "close": closes[1]},
        ]
        pd.DataFrame(rows).to_csv(fix / f"{label}.csv", index=False)
    # 亚太：日韩温和走弱
    asia = {
        "NKY": [59944.0, 59934.0],
        "KOSPI": [5241.0, 5214.0],
        "TWJQ": [42043.0, 40963.0],
    }
    for label, closes in asia.items():
        rows = [
            {"date": "2026-12-04", "close": closes[0]},
            {"date": "2026-12-07", "close": closes[1]},
        ]
        pd.DataFrame(rows).to_csv(fix / f"{label}.csv", index=False)
    return fix


def test_cli_fixture_mode(tmp_path):
    fix = _make_fixture_dir(tmp_path)
    out = tmp_path / "reports"
    rc = gs.main(["--fixture-dir", str(fix), "--output-dir", str(out)])
    assert rc == 0

    reports = list(out.glob("ashare_global_signal_*.md"))
    assert len(reports) == 1
    text = reports[0].read_text(encoding="utf-8")
    assert "外盘信号" in text
    assert "纳指" in text

    jsons = list(out.glob("ashare_global_signal_*.json"))
    assert len(jsons) == 1
    payload = json.loads(jsons[0].read_text(encoding="utf-8"))
    # 美股科技领跌 → RISK_OFF
    assert payload["us"]["signal"] == "RISK_OFF"
    # 台湾加权 -2.57% 触发 PANIC
    assert payload["asia"]["signal"] == "PANIC"
    assert payload["synthesized"]["signal"] == "SELL_BIAS"


def test_cli_fixture_empty_dir(tmp_path):
    """fixture 空目录 → 退出码 1（数据不可用），不崩溃。"""
    fix = tmp_path / "fixture"
    fix.mkdir()
    rc = gs.main(["--fixture-dir", str(fix), "--output-dir", str(tmp_path / "reports")])
    assert rc == 1


def test_cli_nasdaq_tech_led_detection(tmp_path):
    """中位数在兜底阈值之上（-0.4 > -0.5），仅纳指 -2.5% → 应判 RISK_OFF（科技领跌）。

    回归守护：_build_rows 的 symbol 必须是 global_math 期望的接口键（.IXIC），
    若写成文件代号（IXIC），纳指查找落空，本用例会退化为 SOFT_OFF。
    """
    fix = tmp_path / "fixture"
    fix.mkdir()
    us = {
        "DJI": [100.0, 99.8],    # -0.2%
        "SPX": [100.0, 99.6],    # -0.4%
        "IXIC": [100.0, 97.5],   # -2.5%
    }
    for label, closes in us.items():
        rows = [
            {"date": "2026-12-04", "close": closes[0]},
            {"date": "2026-12-07", "close": closes[1]},
        ]
        pd.DataFrame(rows).to_csv(fix / f"{label}.csv", index=False)
    out = tmp_path / "reports"
    rc = gs.main(["--fixture-dir", str(fix), "--output-dir", str(out)])
    assert rc == 0
    payload = json.loads(
        list(out.glob("ashare_global_signal_*.json"))[0].read_text(encoding="utf-8")
    )
    assert payload["us"]["signal"] == "RISK_OFF"


def test_cli_marks_stale_taiwan(tmp_path):
    """台湾加权数据滞后（非最新交易日）→ 标 stale，不触发 PANIC。"""
    fix = tmp_path / "fixture"
    fix.mkdir()
    # 日经/首尔是今日(12-07)，台湾停在 12-04
    for label, dates, closes in [
        ("NKY", ["2026-12-04", "2026-12-07"], [59944.0, 59934.0]),
        ("KOSPI", ["2026-12-04", "2026-12-07"], [5241.0, 5214.0]),
        ("TWJQ", ["2026-12-03", "2026-12-04"], [42043.0, 40963.0]),
    ]:
        rows = [{"date": d, "close": c} for d, c in zip(dates, closes)]
        pd.DataFrame(rows).to_csv(fix / f"{label}.csv", index=False)

    out = tmp_path / "reports"
    rc = gs.main(["--fixture-dir", str(fix), "--output-dir", str(out)])
    assert rc == 0
    payload = json.loads(
        list(out.glob("ashare_global_signal_*.json"))[0].read_text(encoding="utf-8")
    )
    # 台湾 stale → 不触发 PANIC；日韩温和走弱 → SOFT
    assert payload["asia"]["signal"] == "SOFT"
    tw = next(r for r in payload["asia_rows"] if r["name"] == "台湾加权")
    assert tw["stale"] is True
