"""期权助手 CLI 测试（TDD red）。"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import options_assistant as oa


def _fixture(tmp_path: Path) -> Path:
    fix = tmp_path / "opt"
    fix.mkdir()
    pd.DataFrame(
        {
            "合约交易代码": [
                "510050C2612A02950",
                "510050P2612A02950",
                "510050C2612A03000",
                "510050P2612A03000",
                "510050C2612A03050",
                "510050P2612A03050",
            ],
            "当前价": [0.06, 0.02, 0.04, 0.035, 0.025, 0.06],
            "行权价": [2.95, 2.95, 3.0, 3.0, 3.05, 3.05],
        }
    ).to_csv(fix / "chain.csv", index=False)
    dates = pd.date_range("2025-11-03", periods=300)
    pd.DataFrame({"date": dates, "close": np.linspace(10, 40, 300)}).to_csv(
        fix / "qvix_50etf.csv", index=False
    )
    return fix


def test_fixture_straddle_and_regime(tmp_path):
    fix = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = oa.main(["--fixture-dir", str(fix), "--output-dir", str(out)])
    assert rc == 0
    payload = json.loads(
        next(out.glob("ashare_options_assistant_*.json")).read_text(encoding="utf-8")
    )
    straddle = payload["straddle"]
    assert straddle["strike"] == 3.0
    assert abs(straddle["straddle_cost"] - 0.075) < 1e-9
    qvix = payload["qvix"]["50etf"]
    assert qvix["regime"] == "EXTREME"  # 序列端点为最高 → 分位 100
    md = next(out.glob("ashare_options_assistant_*.md")).read_text(encoding="utf-8")
    assert "跨式" in md and "EXTREME" in md
