"""分红筛选器 CLI fixture 端到端测试（TDD red）。"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import screen_dividends as sd


def _div_rows(specs):
    return pd.DataFrame(
        {
            "公告日期": [s[0] for s in specs],
            "送股": [0] * len(specs),
            "转增": [0] * len(specs),
            "派息": [s[1] for s in specs],
            "进度": [s[2] for s in specs],
            "除权除息日": [s[3] for s in specs],
            "股权登记日": [s[3] for s in specs],
            "红股上市日": [None] * len(specs),
        }
    )


def _fixture(tmp_path: Path) -> tuple[Path, Path]:
    fix = tmp_path / "divs"
    fix.mkdir()
    # 601001：连续 5 年分红（2021-2025）、2025 每股 1.0 元 → 价 10 元时 yield 10%（A 级）
    _div_rows(
        [
            ("2021-05-01", 5.0, "实施", "2021-05-10"),
            ("2022-05-01", 6.0, "实施", "2022-05-10"),
            ("2023-05-01", 7.0, "实施", "2023-05-10"),
            ("2024-05-01", 8.0, "实施", "2024-05-10"),
            ("2025-05-01", 10.0, "实施", "2025-05-10"),
        ]
    ).to_csv(fix / "601001.csv", index=False)
    # 601002：2024 中断 → streak 1，应被 min_streak 过滤
    _div_rows(
        [
            ("2023-05-01", 5.0, "实施", "2023-05-10"),
            ("2025-05-01", 12.0, "实施", "2025-05-10"),
        ]
    ).to_csv(fix / "601002.csv", index=False)
    # 601003：连续但 yield 低（每股 0.1 元 / 价 20 = 0.5%）→ 被 min_yield 过滤
    _div_rows(
        [
            ("2023-05-01", 1.0, "实施", "2023-05-10"),
            ("2024-05-01", 1.0, "实施", "2024-05-10"),
            ("2025-05-01", 1.0, "实施", "2025-05-10"),
        ]
    ).to_csv(fix / "601003.csv", index=False)
    meta = tmp_path / "meta.csv"
    pd.DataFrame(
        {
            "code": ["601001", "601002", "601003"],
            "name": ["高分红A", "中断B", "低息C"],
            "price": [10.0, 12.0, 20.0],
            "float_mv_yi": [80.0, 60.0, 100.0],
            "pe_ttm": [8.0, 15.0, 25.0],
        }
    ).to_csv(meta, index=False)
    return fix, meta


def test_fixture_run_filters_and_grades(tmp_path):
    fix, meta = _fixture(tmp_path)
    out = tmp_path / "reports"
    rc = sd.main(
        [
            "--fixture-dir",
            str(fix),
            "--meta-file",
            str(meta),
            "--output-dir",
            str(out),
            "--min-yield",
            "2.0",
            "--min-streak",
            "3",
        ]
    )
    assert rc == 0
    payload = json.loads(next(out.glob("ashare_dividend_*.json")).read_text(encoding="utf-8"))
    codes = [c["code"] for c in payload["candidates"]]
    assert codes == ["601001"]  # 只有 601001 通过
    cand = payload["candidates"][0]
    assert cand["grade"] == "A"
    assert cand["streak"] == 5
    assert cand["yield_pct"] == 10.0
    assert cand["growth_pct"] == 25.0
    md = next(out.glob("ashare_dividend_*.md")).read_text(encoding="utf-8")
    assert "高分红A" in md and "中断B" not in md


def test_gate_header(tmp_path):
    fix, meta = _fixture(tmp_path)
    out = tmp_path / "reports"
    gate = tmp_path / "gate.json"
    gate.write_text(
        json.dumps({"level": "SEVERE", "position_cap_pct": 0}),
        encoding="utf-8",
    )
    rc = sd.main(
        [
            "--fixture-dir",
            str(fix),
            "--meta-file",
            str(meta),
            "--output-dir",
            str(out),
            "--gate-file",
            str(gate),
        ]
    )
    assert rc == 0
    md = next(out.glob("ashare_dividend_*.md")).read_text(encoding="utf-8")
    assert "SEVERE" in md
