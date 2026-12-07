#!/usr/bin/env python3
"""A股市场总闸门 CLI：派发日监控 + FTD 跟进日，输出闸门等级与新仓上限。

用法：
    # 拉取指数日线（腾讯主源，东财兜底）并生成报告
    python3 skills/ashare-market-gate/scripts/market_gate.py --output-dir reports/

    # 强制刷新缓存
    python3 skills/ashare-market-gate/scripts/market_gate.py --refresh

    # 离线冒烟（fixture 目录放 sh000001.csv / sz399006.csv / sh000688.csv）
    python3 skills/ashare-market-gate/scripts/market_gate.py --fixture-dir tests/fixtures/

输出：
    reports/ashare_market_gate_YYYYMMDD.md / .json   中文报告与结构化结果
    data/ashare/market_gate.json                     最新状态（供筛选器/盯盘消费）

退出码：0 成功；1 数据全部失败；2 缺少依赖。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_loader as dl
import gate_combiner as gc
import report_generator as rg
from models import INDICES

DEFAULT_STATE_FILE = Path(__file__).resolve().parents[3] / "data" / "ashare" / "market_gate.json"


def _load_bars(fixture_dir: str | None, refresh: bool, source: str) -> dict:
    """返回 {symbol: bars_df}。"""
    bars = {}
    for cfg in INDICES:
        if fixture_dir:
            path = Path(fixture_dir) / f"{cfg.symbol}.csv"
            if path.exists():
                bars[cfg.symbol] = pd.read_csv(path, dtype={"date": str})
            else:
                bars[cfg.symbol] = pd.DataFrame(columns=dl.BAR_COLUMNS)
        else:
            bars[cfg.symbol] = dl.get_index_bars(cfg.symbol, refresh=refresh, source=source)
    return bars


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股市场总闸门：派发日 + FTD 跟进日")
    parser.add_argument("--output-dir", default="reports", help="报告输出目录")
    parser.add_argument(
        "--state-file", default=str(DEFAULT_STATE_FILE), help="闸门状态 JSON 路径（供其他工具消费）"
    )
    parser.add_argument("--refresh", action="store_true", help="强制刷新指数日线缓存")
    parser.add_argument(
        "--source",
        choices=["auto", "tx", "em"],
        default="auto",
        help="指数日线数据源（默认 auto：腾讯优先）",
    )
    parser.add_argument("--fixture-dir", help="离线模式：从该目录读指数 CSV，不触网")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    bars_map = _load_bars(args.fixture_dir, args.refresh, args.source)
    results = [gc.evaluate_index(cfg, bars_map[cfg.symbol]) for cfg in INDICES]
    if all(r.data_error for r in results):
        print("错误: 全部指数数据获取失败", file=sys.stderr)
        return 1

    date = datetime.now().strftime("%Y-%m-%d")
    gate = gc.build_gate(results, date)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d")
    (out_dir / f"ashare_market_gate_{stamp}.md").write_text(
        rg.render_markdown(gate), encoding="utf-8"
    )
    payload = json.dumps(rg.to_json_dict(gate), ensure_ascii=False, indent=2)
    (out_dir / f"ashare_market_gate_{stamp}.json").write_text(payload + "\n", encoding="utf-8")

    state_path = Path(args.state_file)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(payload + "\n", encoding="utf-8")

    print(rg.render_markdown(gate))
    print(f"报告已保存: {out_dir}/ashare_market_gate_{stamp}.md | 状态: {state_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
