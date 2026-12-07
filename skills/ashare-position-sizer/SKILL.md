---
name: ashare-position-sizer
description: A股仓位计算器：按风险预算算整手股数、仓位上限截断、涨跌停价与交易成本（佣金/印花税/过户费）。Use when the user asks about A股仓位、买多少股、止损仓位、涨跌停价、交易成本.
---

# A股仓位计算器（ashare-position-sizer）

移植自美股 `position-sizer`。美股版忽略整手与交易税费；A 股版补齐：
100 股整手、涨跌停价、佣金/印花税/过户费。

## When to Use

- 给定入场价/止损价，算该买多少股（含整手向下取整）
- 检查计划是否超过仓位上限
- 估算买入/卖出成本与税费
- 核对涨跌停价（10/20/30cm 板）

## Script Usage

```bash
python3 skills/ashare-position-sizer/scripts/position_sizer.py \
  --entry 20 --stop 18.8 --account 100000 --risk-pct 1.0 \
  --max-position-pct 20 --prev-close 19.5 --board-pct 10 --output-dir reports/
```

输出 JSON（同时写入 `reports/ashare_position_YYYYMMDD.json`）：股数、风险额、
市值、涨跌停价、买入/卖出成本。`--target` 提供目标价时计算卖出成本。

## Rules

- 股数 = 风险预算 / 每股风险，向下取 100 股整手
- 仓位上限：`账户 × max_position_pct% / 入场价`，向下取整手，取较小值
- 佣金 0.025%（最低 5 元）、印花税 0.05%（仅卖出）、过户费 0.001%（双向）

## Resources

- `references/methodology.md` — 成本假设、涨跌停四舍五入与局限
