---
name: ashare-pead-lite
description: A股 PEAD-lite 筛选：用业绩报表公告日定位事件，过滤正向反应日（1%-13%），跟踪 MONITORING/PULLBACK/BREAKOUT/EXPIRED 阶段并按盈利惊喜、反应强度、漂移质量与结构评分。Use when the user asks about 财报后漂移、PEAD、业绩超预期选股、公告后走势.
---

# A股 PEAD-lite（ashare-pead-lite）

移植自美股技能 `pead-screener`。美股版做「红蜡烛回撤 → 突破」的二阶段形态；
A股版先做事件过滤与阶段状态机，形态部分保留 PULLBACK/BREAKOUT 两态。

## When to Use

- 财报公告后寻找仍在漂移窗口（20 个交易日内）的强势股
- 区分「刚突破」（BREAKOUT，可考虑入场）与「已过期」（EXPIRED，仅记录）
- 与市场闸门联动：CAUTION/HIGH 时收紧对 BREAKOUT 的仓位

## Script Usage

```bash
# 在线模式（默认回看 45 天公告 + 净利同比 ≥20%）
python3 skills/ashare-pead-lite/scripts/screen_pead.py --output-dir reports/

# 放宽/收紧
python3 skills/ashare-pead-lite/scripts/screen_pead.py --lookback-days 60 --min-surprise 30
python3 skills/ashare-pead-lite/scripts/screen_pead.py --min-reaction 0.02 --max-reaction 0.11

# 离线 fixture
python3 skills/ashare-pead-lite/scripts/screen_pead.py --fixture-dir <dir> --output-dir <dir>
```

## Method

1. 事件日 = 公告日后的首个交易日；反应日收益 = 事件日收盘 / 前收盘 − 1。
2. 过滤：反应收益 ∈ [1%, 13%]（排除无反应与一字板/接近涨停不可交易）。
3. 阶段：MONITORING（事件后 1–2 日）→ PULLBACK → BREAKOUT；
   跌破反应日最低价或事件后 >20 日 → EXPIRED。
4. 评分（0-100）：盈利惊喜 30 + 反应强度 30 + 漂移质量 25 + 结构 15。
   等级：A ≥70；B ≥55；C <55。

## Output

`reports/ashare_pead_YYYYMMDD.md / .json`：代码、名称、公告日、阶段、总分、等级、
净利同比、反应收益、量比、事件后漂移；头部含闸门状态与财报期。

## Resources

- `references/methodology.md` — 事件定义、阶段规则、评分与 A 股适配局限
