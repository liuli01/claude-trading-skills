"""中文回测报告渲染（markdown + JSON）。

按用户偏好输出中文（覆盖仓库英文输出约定）。
"""

from __future__ import annotations

import json
from datetime import datetime

SOURCE_NAME = {"momentum": "动量筛选", "stockbee": "Stockbee 信号", "vcp": "VCP 筛选"}
HORIZON_LABEL = {1: "T+1", 5: "T+5", 10: "T+10", 20: "T+20"}
HORIZONS = (1, 5, 10, 20)

BIAS_NOTES = [
    "**幸存者偏差**：用“今日沪深300成分”回看历史，漏掉期间被调出/退市的股票，结果**偏乐观**",
    "**涨停不可买**：次日一字涨停实际无法成交，收益为纸面值，占比见下表“一字涨停”列",
    "**样本自相关**：同一股票可能连续多日入选，事件非独立，显著性结论按上界解读",
    "**粗筛放宽**：腾讯源日线缺换手率/成交额，float_mv/turnover 过滤无法重建（沪深300池隐含流动性），仅做“价格/非ST/有量”粗筛",
    "**数据源差异**：Stockbee 的 big_turnover 触发需成交额（腾讯源缺失），回测与实盘腾讯源一致均不触发",
    "**单一区间**：未做跨牛熊样本外检验",
]


def render_markdown(
    summary: dict,
    grade_strat: dict,
    year_strat: dict,
    meta: dict,
    limit_up_share: dict,
) -> str:
    lines = [
        f"# A股信号源历史回测（{meta['date']}）",
        "",
        f"> 股票池：{meta['pool']}｜区间：{meta['start']} ~ {meta['end']}"
        f"｜入场：信号次日开盘价｜基准：池等权｜成本：往返约 {meta['friction']}",
        "",
        "> ⚠️ 研究工具：开放式 forward 收益统计（非完整交易策略），含多种偏差，结论仅作探索参考，不构成投资建议。",
        "",
        "## 概览",
        "",
        "| 信号源 | 信号数 |",
        "|---|---|",
    ]
    for src in ("momentum", "stockbee", "vcp"):
        lines.append(f"| {SOURCE_NAME[src]} | {summary[src]['total_signals']} |")
    lines.append("")

    for src in ("momentum", "stockbee", "vcp"):
        block = summary[src]
        lines += [
            f"## {SOURCE_NAME[src]}",
            "",
            "### 各持有期收益（含成本，相对等权基准）",
            "",
            "| 持有期 | 样本数 | 平均收益% | 中位% | 胜率% | 平均超额% | 超额中位% | 超胜率% | t值 | p值 |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for h in HORIZONS:
            hb = block[f"h{h}"]
            lines.append(
                f"| {HORIZON_LABEL[h]} | {hb['n']} | {hb['mean']} | {hb['median']} "
                f"| {hb['win_rate']} | {hb['mean_excess']} | {hb['median_excess']} "
                f"| {hb['excess_win_rate']} | {hb['t_excess']} | {hb['p_excess']} |"
            )
        lu = limit_up_share.get(src, {})
        if lu.get("count"):
            lines.append(
                f"\n一字涨停（不可买）占比：{lu['pct']}%（{lu['count']}/{lu['total']}）"
            )
        lines += ["", "### 评级分层（T+20）", "",
                  "| 评级 | 样本数 | 平均收益% | 中位% | 胜率% | 平均超额% | 超胜率% |",
                  "|---|---|---|---|---|---|---|"]
        for grade, gs in grade_strat[src].items():
            lines.append(
                f"| {grade} | {gs['n']} | {gs['mean']} | {gs['median']} "
                f"| {gs['win_rate']} | {gs['mean_excess']} | {gs['excess_win_rate']} |"
            )
        lines += ["", "### 年份分层（T+20，时间稳健性）", "",
                  "| 年份 | 样本数 | 平均收益% | 中位% | 胜率% | 平均超额% | 超胜率% |",
                  "|---|---|---|---|---|---|---|"]
        for year, ys in year_strat[src].items():
            lines.append(
                f"| {year} | {ys['n']} | {ys['mean']} | {ys['median']} "
                f"| {ys['win_rate']} | {ys['mean_excess']} | {ys['excess_win_rate']} |"
            )
        lines.append("")

    lines += [
        "## 偏差与限制",
        "",
        "> 以下偏差会系统性影响结论，解读时必须纳入：",
        "",
    ]
    lines += [f"- {n}" for n in BIAS_NOTES]
    lines.append("")
    return "\n".join(lines) + "\n"


def save_reports(
    out_dir,
    date_str: str,
    summary: dict,
    grade_strat: dict,
    year_strat: dict,
    meta: dict,
    limit_up_share: dict,
) -> tuple:
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(summary, grade_strat, year_strat, meta, limit_up_share)
    md_path = out_dir / f"ashare_signal_backtest_{date_str}.md"
    md_path.write_text(md, encoding="utf-8")
    payload = {
        "date": date_str,
        "meta": meta,
        "summary": summary,
        "grade_strat": grade_strat,
        "year_strat": year_strat,
        "limit_up_share": limit_up_share,
        "generated_at": datetime.now().isoformat(),
    }
    json_path = out_dir / f"ashare_signal_backtest_{date_str}.json"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return md_path, json_path
