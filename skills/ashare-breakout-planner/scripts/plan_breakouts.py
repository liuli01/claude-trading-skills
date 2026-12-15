"""A股突破交易计划 CLI：读取 VCP 报告，生成买入/止损/2R/3R 计划。

用法：
    # 默认读取最新的 reports/ashare_vcp_*.json，并按闸门限仓
    python3 skills/ashare-breakout-planner/scripts/plan_breakouts.py \
        --account 100000 --risk-pct 1.0 --max-position-pct 20

    # 指定 VCP 报告
    python3 skills/ashare-breakout-planner/scripts/plan_breakouts.py --vcp-file reports/ashare_vcp_20261202.json

输出：reports/ashare_breakout_plans_YYYYMMDD.{md,json}
退出码：0 成功；1 无可用 VCP 报告。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import breakout_plan as bp

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "ashare"))
import industry_tag as itag

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_GATE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
REPORTS_DIR = _REPO_ROOT / "reports"
MAX_DISTANCE_PCT = 8.0


def _load(path: Path | None) -> dict | None:
    if path and path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def _latest_vcp() -> Path | None:
    files = sorted(REPORTS_DIR.glob("ashare_vcp_*.json"))
    return files[-1] if files else None


def _latest_global() -> Path | None:
    files = sorted(REPORTS_DIR.glob("ashare_global_signal_*.json"))
    return files[-1] if files else None


def _global_signal(path: Path | None) -> str | None:
    """从外盘信号报告读合成状态（RISK_ON/NEUTRAL/CAUTIOUS/SELL_BIAS），缺失返回 None。"""
    data = _load(path)
    if not data:
        return None
    return (data.get("synthesized") or {}).get("signal")


def render_markdown(
    plans: list[dict], gate: dict | None, date_str: str, global_signal: str | None = None
) -> str:
    lines = [f"# A股突破交易计划（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
    if global_signal:
        lines.append(f"> 外盘信号: {global_signal}")
        if global_signal == "SELL_BIAS":
            lines.append(
                "> ⚠️ 外盘 SELL_BIAS：计划**半仓可执行**（2026-12 验证：突破后5/10日质量"
                "无系统性惩罚，硬否决降级为半仓；当日方向仍偏弱，勿追高）。"
            )
        elif global_signal != "RISK_ON":
            lines.append(
                "> ⚠️ 回测结论：VCP 买点以 RISK_ON 日为主执行窗（RISK_ON +0.43R～+0.57R），"
                "当前外盘状态下今日计划**仅供观望**，不建议下单。"
            )
    elif global_signal is None:
        lines.append("> 外盘信号: 缺失（actionable 未知，请先运行 ashare-global-signal）")
    lines.append("")
    lines += [
        "> 买点 = VCP 最近收缩高点，buy-stop 挂单价（10 个交易日内有效，未上穿不入场，"
        "一字涨停日不成交；开盘超买点 5% 放弃）。止损混合锚定 = max(买点×(1−止损%), 成交价×0.93)，"
        "表中止损为按买点成交的参考值。A股 T+1，购入当日不可卖出。",
        "",
        "| 代码 | 名称 | 行业 | 等级 | 买点 | 止损 | 止损% | 股数 | 市值 | 风险额 | 2R | 3R | 限制 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for p in plans:
        capped = {"risk_budget": "风险预算", "max_position": "仓位上限"}.get(
            p["capped_by"], p["capped_by"]
        )
        lines.append(
            f"| {p['code']} | {p['name']} | {p.get('industry', '—')} | {p['grade']} | {p['entry']} | {p['stop']} "
            f"| {p['stop_pct']} | {p['shares']} | {p['position_value']} "
            f"| {p['risk_amount']} | {p['target_2r']} | {p['target_3r']} | {capped} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股突破交易计划（消费 VCP 报告）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--vcp-file", help="默认取 reports/ashare_vcp_*.json 最新")
    parser.add_argument("--account", type=float, default=100000)
    parser.add_argument("--risk-pct", type=float, default=1.0)
    parser.add_argument("--max-position-pct", type=float, default=20.0)
    parser.add_argument("--min-grade", default="B", choices=["A", "B"])
    parser.add_argument("--max-distance-pct", type=float, default=MAX_DISTANCE_PCT)
    parser.add_argument("--gate-file", default=str(DEFAULT_GATE))
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument(
        "--chase-cap-pct",
        type=float,
        default=5.0,
        help="追高上限：开盘超买点此比例放弃交易；0 或负数表示不设上限",
    )
    parser.add_argument(
        "--global-file",
        help="外盘信号报告；默认取 reports/ashare_global_signal_*.json 最新",
    )
    parser.add_argument("--no-global", action="store_true", help="不读取外盘信号")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    vcp_path = Path(args.vcp_file) if args.vcp_file else _latest_vcp()
    vcp = _load(vcp_path)
    if not vcp:
        print("错误: 找不到 VCP 报告，请先运行 ashare-vcp", file=sys.stderr)
        return 1

    gate = None if args.no_gate else _load(Path(args.gate_file))
    cap = args.max_position_pct
    if gate:
        cap = min(cap, float(gate.get("position_cap_pct", 100)))

    # 波动率聚集 → 风险缩放：取三指数中最大 amp_ratio（保守口径，图谱 t=21~28）
    index_amp = None
    if gate:
        amps = [ix.get("amp_ratio") for ix in gate.get("indices", []) if ix.get("amp_ratio")]
        if amps:
            index_amp = max(amps)
            if index_amp >= 2.0:
                print(f"警告: 指数高波动（最大振幅比 {index_amp}），风险预算将缩放", file=sys.stderr)

    # 外盘状态：RISK_ON 才执行买入（回测验证 §5/§8）；缺失不阻断链路
    gsig = None
    if not args.no_global:
        gpath = Path(args.global_file) if args.global_file else _latest_global()
        gsig = _global_signal(gpath)
        if gsig is None:
            print("警告: 外盘信号缺失，计划 actionable 未知", file=sys.stderr)
    # actionable: True=可执行 / False=观望 / None=外盘未知
    actionable = None if gsig is None else (gsig == "RISK_ON")
    sell_bias = gsig == "SELL_BIAS"
    if sell_bias:
        # 2026-12 验证：外盘坏夜对突破后5/10日质量无系统性惩罚 → 硬否决降级为半仓
        actionable = True

    grade_ok = {"A"} if args.min_grade == "A" else {"A", "B"}
    dist_ok = lambda d: d is not None and -2.0 <= d <= args.max_distance_pct  # noqa: E731
    plans: list[dict] = []
    for c in vcp.get("candidates", []):
        if c.get("grade") not in grade_ok:
            continue
        if c.get("extended") or c.get("grade") == "EXT":
            continue  # 延伸过度：不设买点
        if not dist_ok(c.get("distance_to_pivot_pct")):
            continue
        industry = itag.classify(c["name"])
        industry_factor = 0.5 if sell_bias else 1.0
        plan = bp.plan_trade(
            pivot=float(c["pivot"]),
            final_depth_pct=c.get("final_depth_pct"),
            account=args.account,
            risk_pct=args.risk_pct,
            max_position_pct=cap,
            chase_cap_pct=args.chase_cap_pct if args.chase_cap_pct > 0 else None,
            amp_ratio=index_amp,
            industry_factor=industry_factor,
        )
        if sell_bias:
            plan["notes"].append(
                "SELL_BIAS：外盘非 RISK_ON，风险预算减半（半仓执行；"
                "突破质量验证无系统性惩罚，故降级而非否决）"
            )
        plans.append(
            {
                "code": c["code"],
                "name": c["name"],
                "grade": c["grade"],
                "vcp_total": c.get("total"),
                "actionable": actionable,
                "industry": industry,
                **plan,
            }
        )

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(plans, gate, date_str, gsig)
    (out_dir / f"ashare_breakout_plans_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "gate_level": gate["level"] if gate else None,
        "position_cap_pct": cap,
        "global_signal": gsig,
        "plans": plans,
        "vcp_file": str(vcp_path),
    }
    (out_dir / f"ashare_breakout_plans_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_breakout_plans_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
