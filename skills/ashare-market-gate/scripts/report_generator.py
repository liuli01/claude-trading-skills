"""报告生成：中文 markdown + JSON 结构化输出。"""

from __future__ import annotations

from dataclasses import asdict

from models import GateResult

_FTD_STATE_CN = {
    "NO_SIGNAL": "无信号",
    "CORRECTION": "回调中",
    "RALLY_ATTEMPT": "反弹尝试(Day1-3)",
    "FTD_WINDOW": "FTD 窗口(Day4-10)",
    "FTD_CONFIRMED": "FTD 已确认",
    "UPTREND_RESUMED": "趋势恢复(创新高)",
    "RALLY_FAILED": "反弹失败",
    "FTD_INVALIDATED": "FTD 失效",
}

_LEVEL_ICON = {"NORMAL": "🟢", "CAUTION": "🟡", "HIGH": "🟠", "SEVERE": "🔴"}


def render_markdown(gate: GateResult) -> str:
    icon = _LEVEL_ICON[gate.level]
    lines = [
        f"# A股市场总闸门（{gate.date}）",
        "",
        f"## {icon} 闸门等级：{gate.level} ｜ 新仓上限建议：{gate.position_cap_pct}%",
        "",
        "> 派发日：收盘跌≥0.2%且放量，25个交易日内有效（反弹5%提前失效）；"
        "FTD：回调后第4-10天放量大涨（上证≥1.0%/创业板≥1.5%/科创50≥2.0%）。",
        "",
        "## 各指数状态",
        "",
        "| 指数 | 收盘 | 派发日 d5/d15/d25 | MA50 | FTD 状态 | 连涨/跌 | 乖离MA20 | 风险 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in gate.index_results:
        ma = ("下方 ⚠️" if r.below_ma50 else "上方") if r.below_ma50 is not None else "—"
        ftd_cn = _FTD_STATE_CN.get(r.ftd_state, r.ftd_state)
        day = r.ftd_detail.get("rally_day")
        if day and r.ftd_state in ("RALLY_ATTEMPT", "FTD_WINDOW"):
            ftd_cn += f" 第{day}天"
        if r.data_error:
            ftd_cn = f"数据缺失（{r.data_error}）"
        m = r.momentum
        streak = f"涨{m['up_streak']}" if m["up_streak"] > 0 else (f"跌{m['down_streak']}" if m["down_streak"] > 0 else "—")
        dev = f"{m['deviation_pct']}%" if m["deviation_pct"] is not None else "—"
        lines.append(
            f"| {r.name} | {r.close:,.2f} | {r.d5}/{r.d15}/{r.d25} | {ma} | {ftd_cn} | {streak} | {dev} | {r.risk_level} |"
        )

    lines += ["", "## 备注", ""]
    lines += [f"- {n}" for n in gate.notes]

    active_dds = [(r.name, d) for r in gate.index_results for d in r.dd_records]
    if active_dds:
        lines += [
            "",
            "## 活跃派发日明细",
            "",
            "| 指数 | 日期 | 收盘 | 跌幅% | 距今天数 |",
            "|---|---|---|---|---|",
        ]
        for name, d in active_dds:
            lines.append(
                f"| {name} | {d.date} | {d.close:,.2f} | {d.pct_change:.2f} | {d.age_sessions} |"
            )
    return "\n".join(lines) + "\n"


def to_json_dict(gate: GateResult) -> dict:
    return {
        "date": gate.date,
        "level": gate.level,
        "position_cap_pct": gate.position_cap_pct,
        "notes": gate.notes,
        "indices": [
            {
                "symbol": r.symbol,
                "name": r.name,
                "latest_date": r.latest_date,
                "close": r.close,
                "d5": r.d5,
                "d15": r.d15,
                "d25": r.d25,
                "below_ma50": r.below_ma50,
                "risk_level": r.risk_level,
                "ftd_state": r.ftd_state,
                "ftd_detail": r.ftd_detail,
                "data_error": r.data_error,
                "dd_active": [asdict(d) for d in r.dd_records],
                "momentum": r.momentum,
                "amp_ratio": r.amp_ratio,
            }
            for r in gate.index_results
        ],
    }
