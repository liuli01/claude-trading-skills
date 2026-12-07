#!/usr/bin/env python3
"""A股 Stockbee 信号筛选 CLI：动量爆发 + 衰竭锤子，闸门感知。

用法：
    # 全市场扫描（复用 data_layer 股票池/快照/日线缓存）
    python3 skills/ashare-stockbee-signals/scripts/screen_stockbee.py --output-dir reports/

    # 离线冒烟（fixture 目录放 <code>.csv 日线）
    python3 skills/ashare-stockbee-signals/scripts/screen_stockbee.py --fixture-dir <dir> --no-gate

输出：reports/ashare_stockbee_YYYYMMDD.md / .json
退出码：0 成功；1 数据不可用；2 缺少依赖。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exhaustion_hammer as eh
import momentum_burst as mb

_REPO_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
if str(_ASHARE) not in sys.path:
    sys.path.insert(0, str(_ASHARE))
if str(_REPO_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_REPO_SCRIPTS))

DEFAULT_GATE_FILE = Path(__file__).resolve().parents[3] / "data" / "ashare" / "market_gate.json"


def load_gate(gate_file: Path, no_gate: bool) -> dict | None:
    if no_gate:
        return None
    try:
        return json.loads(gate_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _apply_gate(signals: list[dict], gate: dict | None) -> None:
    """闸门感知：SEVERE 全部降级（禁止开仓）；HIGH 加警告标记。"""
    if not gate:
        return
    if gate["level"] == "SEVERE":
        for s in signals:
            s["downgraded"] = True
            s["gate_note"] = "闸门 SEVERE：禁止开新仓"
    elif gate["level"] == "HIGH":
        for s in signals:
            s["warning"] = True
            s["gate_note"] = "闸门 HIGH：高位风险，谨慎开仓"


def _bar_price_fields(bars: pd.DataFrame) -> dict:
    """信号日价格字段：取自与信号同一根 K 线（bar 收盘），避免快照/日线时基错位。

    此前 price/change_pct 来自实时快照（时刻取决于快照缓存刷新时间），
    与 bar 信号日可能差一天——报告里"信号日价格"实际是前一日的。
    """
    price = float(bars.iloc[-1]["close"])
    prev_close = float(bars.iloc[-2]["close"])
    change = (price / prev_close - 1) * 100 if prev_close > 0 else None
    return {
        "price": round(price, 2),
        "change_pct": round(change, 2) if change is not None else None,
    }


def _scan_fixture(fixture_dir: str, kind: str) -> list[dict]:
    """离线模式：目录下每个 <code>.csv 视为一只股票的日线。"""
    signals: list[dict] = []
    for path in sorted(Path(fixture_dir).glob("*.csv")):
        bars = pd.read_csv(path, dtype={"date": str})
        code = path.stem
        if kind in ("both", "burst"):
            r = mb.evaluate_burst(bars)
            if r:
                signals.append({"code": code, "name": code, **_bar_price_fields(bars), **r})
        if kind in ("both", "hammer"):
            r = eh.evaluate_hammer(bars)
            if r:
                signals.append({"code": code, "name": code, **_bar_price_fields(bars), **r})
    return signals


def _scan_real(
    kind: str,
    refresh_snapshot: bool,
    max_candidates: int,
    codes: list[str] | None,
    source: str = "auto",
) -> list[dict]:
    """在线模式：data_layer 快照粗筛 → 日线缓存 → 双信号评估。"""
    try:
        import akshare  # noqa: F401  # data_layer 运行依赖，显式探针保证可检出
    except ImportError:
        print(
            "错误: 缺少依赖 akshare。安装: pip install -r skills/ashare-stockbee-signals/requirements.txt",
            file=sys.stderr,
        )
        sys.exit(2)
    import data_layer as dl
    import screen_momentum as sm

    if codes:
        candidates = pd.DataFrame(
            {
                "code": codes,
                "name": codes,
                "price": [None] * len(codes),
                "change_pct": [None] * len(codes),
            }
        )
    else:
        snapshot = dl.get_snapshot(refresh=refresh_snapshot)
        if snapshot.empty:
            print("错误: 快照为空，无法粗筛", file=sys.stderr)
            sys.exit(1)
        candidates = sm.coarse_filter(snapshot)
        candidates, total = sm.select_stage2(candidates, max_candidates)
        print(f"Stage 1 完成: 粗筛 {total} 只，按换手率取前 {len(candidates)} 只...")

    code_list = list(candidates["code"])
    result = dl.update_bars_cache(code_list, source=source)
    print(f"日线更新: 成功 {result['ok']}，失败 {len(result['failed'])}")

    signals: list[dict] = []
    failed = set(result["failed"])
    for _, row in candidates.iterrows():
        if row["code"] in failed:
            continue
        bars = dl.get_daily_bars(row["code"])
        if len(bars) < 2:
            continue
        price_fields = _bar_price_fields(bars)
        if kind in ("both", "burst"):
            r = mb.evaluate_burst(bars)
            if r:
                signals.append(
                    {
                        "code": row["code"],
                        "name": row["name"],
                        **price_fields,
                        **r,
                    }
                )
        if kind in ("both", "hammer"):
            r = eh.evaluate_hammer(bars)
            if r:
                signals.append(
                    {
                        "code": row["code"],
                        "name": row["name"],
                        **price_fields,
                        **r,
                    }
                )
    return signals


def render_markdown(signals: list[dict], gate: dict | None, date_str: str) -> str:
    lines = [f"# A股 Stockbee 信号报告（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    today_iso = datetime.strptime(date_str, "%Y%m%d").strftime("%Y-%m-%d")

    def _note(s: dict) -> str:
        """闸门备注 + 信号日非当日（bar 缓存滞后）标注。"""
        parts = []
        if str(s.get("date", ""))[:10] != today_iso:
            parts.append(f"非当日({str(s.get('date', ''))[:10]})")
        if s.get("gate_note"):
            parts.append(s["gate_note"])
        return "；".join(parts)

    burst = sorted(
        (s for s in signals if s["signal"] == "momentum_burst"), key=lambda s: -s["score"]
    )
    hammer = sorted(
        (s for s in signals if s["signal"] == "exhaustion_hammer"), key=lambda s: -s["score"]
    )
    lines += [
        f"## 动量爆发（{len(burst)} 只）",
        "",
        "| 代码 | 名称 | 信号日期 | 触发 | 日涨幅% | 收盘位置% | 止损距离% | 评分 | 评级 | 备注 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in burst:
        lines.append(
            f"| {s['code']} | {s['name']} | {str(s.get('date', ''))[:10]} | {','.join(s['triggers'])} "
            f"| {s['day_gain_pct']} | {s['close_location_pct']} "
            f"| {s['risk_pct_to_stop']} | {s['score']} | {s['grade']} | {_note(s)} |"
        )
    lines += [
        "",
        f"## 衰竭锤子（{len(hammer)} 只）",
        "",
        "| 代码 | 名称 | 信号日期 | 回撤% | 下影% | 量比 | 收盘位置% | 评分 | 评级 | 备注 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in hammer:
        lines.append(
            f"| {s['code']} | {s['name']} | {str(s.get('date', ''))[:10]} | {s['pullback_pct']} "
            f"| {s['lower_wick_pct']} | {s['volume_ratio']} "
            f"| {s['close_location_pct']} | {s['score']} | {s['grade']} | {_note(s)} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股 Stockbee 信号筛选（动量爆发 + 衰竭锤子）")
    parser.add_argument("--type", choices=["both", "burst", "hammer"], default="both")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--max-candidates", type=int, default=400)
    parser.add_argument("--refresh-snapshot", action="store_true")
    parser.add_argument("--codes", nargs="*", help="调试用：只跑指定代码")
    parser.add_argument("--fixture-dir", help="离线模式：从该目录读 <code>.csv 日线，不触网")
    parser.add_argument("--gate-file", default=str(DEFAULT_GATE_FILE), help="市场闸门状态 JSON")
    parser.add_argument("--no-gate", action="store_true", help="不读取市场闸门状态")
    parser.add_argument(
        "--bar-source",
        choices=["auto", "em", "tx"],
        default="auto",
        help="日线数据源：auto=东财失败自动切腾讯（默认），em=仅东财，tx=仅腾讯",
    )
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    gate = load_gate(Path(args.gate_file), args.no_gate)
    if args.fixture_dir:
        signals = _scan_fixture(args.fixture_dir, args.type)
    else:
        signals = _scan_real(
            args.type,
            args.refresh_snapshot,
            args.max_candidates,
            args.codes,
            source=args.bar_source,
        )
    signals.sort(key=lambda s: -s["score"])
    _apply_gate(signals, gate)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"ashare_stockbee_{date_str}.md").write_text(
        render_markdown(signals, gate, date_str), encoding="utf-8"
    )
    payload = {"date": date_str, "count": len(signals), "gate": gate, "signals": signals}
    json_path = out_dir / f"ashare_stockbee_{date_str}.json"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(render_markdown(signals, gate, date_str))
    print(f"报告已保存: {json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
