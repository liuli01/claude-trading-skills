---
name: ashare-downtrend-duration
description: A股下跌时长分析：滚动窗口峰谷检测识别回调段（深度≥5%、持续≥3交易日），统计时长分布并按市值分层，输出 HTML 直方图。Use when the user asks about A股回调时长、下跌持续多久、峰谷分析、调整周期统计.
---

# A股下跌时长分析（ashare-downtrend-duration）

移植自美股技能 `downtrend-duration-analyzer`。回答"回调通常持续多久"——
用历史峰→谷下跌段的时长分布校准抄底/补仓的耐心预期。

## When to Use

- 评估当前回调在历史上的时长分位（P25/P50/P75/P90）
- 对比大/中/小市值股票的回调时长差异（A股实测：大盘股回调更短）
- 为衰竭锤子等反转买点提供"回调是否够久"的参考坐标

## Script Usage

```bash
# 在线模式：快照粗筛后取样（默认 200 只高换手），扫描日线缓存
python3 skills/ashare-downtrend-duration/scripts/run_downtrend_duration.py \
  --output-dir reports/ --max-candidates 200

# 指定代码 / 离线 fixture
python3 skills/ashare-downtrend-duration/scripts/run_downtrend_duration.py --codes 600519 002194
python3 skills/ashare-downtrend-duration/scripts/run_downtrend_duration.py \
  --fixture-dir <dir> --meta-file <csv> --output-dir <dir>
```

## Method

滚动窗口（20 交易日）检测局部峰/谷 → 峰到其后最深谷的下跌段，
过滤深度 <5% 或持续 <3 交易日 → 时长统计（中位数/均值/P25/P75/P90）。
分组维度用市值分层（small <50亿 / mid 50-200亿 / large ≥200亿），
替代美股版的板块维度（东财板块接口不可用时降级）。

## Output

`reports/ashare_downtrend_YYYYMMDD.md / .json / .html`（纯 SVG 直方图，无第三方依赖）。

## Resources

- `references/methodology.md` — 算法说明与 A股适配差异
