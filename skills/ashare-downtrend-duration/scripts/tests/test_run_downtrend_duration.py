"""下跌时长 CLI 冒烟测试：fixture 模式生成报告与 HTML 直方图。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_downtrend_duration as rd


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "bars"
    fix.mkdir()
    # 构造含一段 -20%/10日 下跌的日线（峰谷两侧各留足 20 日窗口余量）
    closes = [95.0] * 24 + [100.0] + [100 - i * 2.0 for i in range(1, 11)]
    closes += [80 + i * 2.0 for i in range(1, 11)] + [100.0] * 20
    rows = [
        {"date": f"2026-{i % 12 + 1:02d}-{(i % 28) + 1:02d}", "close": c}
        for i, c in enumerate(closes)
    ]
    df = pd.DataFrame(rows)
    df["open"] = df["close"]
    df["high"] = df["close"]
    df["low"] = df["close"]
    df["volume_lots"] = 60000
    df.to_csv(fix / "600001.csv", index=False)
    df.to_csv(fix / "600002.csv", index=False)
    meta = tmp_path / "meta.csv"
    pd.DataFrame(
        {
            "code": ["600001", "600002"],
            "name": ["测试A", "测试B"],
            "float_mv_yi": [30.0, 300.0],
        }
    ).to_csv(meta, index=False)
    return fix


def test_fixture_run(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    meta = tmp_path / "meta.csv"
    rc = rd.main(["--fixture-dir", str(fix), "--meta-file", str(meta), "--output-dir", str(out)])
    assert rc == 0
    md = next(out.glob("ashare_downtrend_*.md")).read_text(encoding="utf-8")
    assert "下跌时长" in md
    assert "small" in md and "large" in md  # 市值分层分组
    payload = json.loads(next(out.glob("ashare_downtrend_*.json")).read_text(encoding="utf-8"))
    assert payload["overall"]["total_downtrends"] == 2  # 两只各一段
    assert payload["by_tier"]["small"]["total_downtrends"] == 1
    html = next(out.glob("ashare_downtrend_*.html")).read_text(encoding="utf-8")
    assert "<svg" in html or "<div" in html  # 直方图存在
