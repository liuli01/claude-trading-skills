"""A股市场顶部风险检测 CLI：合成闸门 / 宽度 / 风格轮动 / 派发日。

用法：
    # 默认读取 data/ashare/market_gate.json 与最新的 reports/ashare_breadth_*.json、
    # reports/ashare_themes_*.json
    python3 skills/ashare-market-top-detector/scripts/detect_market_top.py --output-dir reports/

    # 显式指定输入
    python3 skills/ashare-market-top-detector/scripts/detect_market_top.py \
        --gate-file gate.json --breadth-file breadth.json --themes-file themes.json

输出：reports/ashare_market_top_YYYYMMDD.{md,json}
退出码：0 成功；1 无可用的输入。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import top_risk as tr

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_GATE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
REPORTS_DIR = _REPO_ROOT / "reports"


def _load(path: Path | None) -> dict | None:
    if path and path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def _latest(prefix: str) -> Path | None:
    files = sorted(REPORTS_DIR.glob(f"{prefix}_*.json"))
    return files[-1] if files else None


def render_markdown(result: dict, sources: dict, date_str: str) -> str:
    comp = result["components"]
    lines = [
        f"# A股市场顶部风险（{date_str}）",
        "",
        f"**{result['level']}**（{result['score']}/100）—— {result['advice']}",
        "",
        "| 成分 | 来源 | 贡献分 |",
        "|---|---|---|",
        f"| 闸门 level | {sources.get('gate') or '缺失'} | {comp['gate']} |",
        f"| 宽度分 | {sources.get('breadth') or '缺失'} | {comp['breadth']} |",
        f"| 风格轮动 | {sources.get('rotation') or '缺失'} | {comp['rotation']} |",
        f"| 派发日（d25 最大） | {sources.get('max_d25')} | {comp['distribution']} |",
        "",
        "> 等级：LOW <25 / MEDIUM 25-49 / HIGH 50-74 / EXTREME ≥75。"
        "成分来自已生成的闸门、宽度与主题报告；缺失成分按中性处理并标注。",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股市场顶部风险检测（多成分合成）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--gate-file", default=str(DEFAULT_GATE))
    parser.add_argument("--breadth-file", help="默认取 reports/ashare_breadth_*.json 最新")
    parser.add_argument("--themes-file", help="默认取 reports/ashare_themes_*.json 最新")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    gate = _load(Path(args.gate_file)) if args.gate_file else None
    breadth_path = Path(args.breadth_file) if args.breadth_file else _latest("ashare_breadth")
    themes_path = Path(args.themes_file) if args.themes_file else _latest("ashare_themes")
    breadth = _load(breadth_path)
    themes = _load(themes_path)

    if gate is None and breadth is None and themes is None:
        print("错误: 闸门、宽度、主题报告均不可用，无法评估顶部风险", file=sys.stderr)
        return 1

    gate_level = gate.get("level") if gate else None
    breadth_score = breadth.get("score") if breadth else None
    rotation = (themes.get("rotation") or {}).get("regime") if themes else None
    max_d25 = None
    if gate and gate.get("indices"):
        max_d25 = max((int(ix.get("d25") or 0) for ix in gate["indices"]), default=0)

    result = tr.composite_top_risk(gate_level, breadth_score, rotation, max_d25)
    sources = {
        "gate": gate_level,
        "breadth": breadth.get("level") if breadth else None,
        "rotation": rotation,
        "max_d25": max_d25 if max_d25 is not None else "缺失",
    }

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(result, sources, date_str)
    (out_dir / f"ashare_market_top_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        **result,
        "sources": sources,
        "inputs": {
            "gate": str(args.gate_file) if gate else None,
            "breadth": str(breadth_path) if breadth else None,
            "themes": str(themes_path) if themes else None,
        },
    }
    (out_dir / f"ashare_market_top_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_market_top_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
