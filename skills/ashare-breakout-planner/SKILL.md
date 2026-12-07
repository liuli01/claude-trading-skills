---
name: ashare-breakout-planner
description: A股突破交易计划：读取 VCP 报告，生成买点、止损、2R/3R 目标、整手股数与仓位上限（含 T+1 与闸门限仓）。Use when the user asks about 突破买入计划、VCP 买点、止损位、仓位计算.
---

# A股突破交易计划（ashare-breakout-planner）

移植自美股 `breakout-trade-planner`。美股版消费 VCP 输出并给出订单模板；
A 股版增加整手、T+1、闸门限仓三类约束。

## When to Use

- VCP 筛选出候选后，把形态转成可执行的买入计划
- 按闸门仓位上限自动收缩计划
- 复盘时核对计划价与止损宽度

## Prerequisites

先运行 `ashare-vcp` 生成 `reports/ashare_vcp_*.json`。
建议先运行 `ashare-global-signal` 生成 `reports/ashare_global_signal_*.json`——
计划会按外盘合成状态标注可执行性：**只在 RISK_ON 日执行买入**（回测验证：
RISK_ON +0.43R～+0.57R，其余状态为负），其余状态计划仅供观望。

## Script Usage

```bash
# 默认读取最新 VCP 报告
python3 skills/ashare-breakout-planner/scripts/plan_breakouts.py \
  --account 100000 --risk-pct 1.0 --max-position-pct 20 --output-dir reports/

# 只看 A 级
python3 skills/ashare-breakout-planner/scripts/plan_breakouts.py --min-grade A
```

## Method

- 买点 = VCP 最近收缩高点，**buy-stop 挂单价**：10 个交易日内上穿才入场，
  未上穿不入场；一字涨停日不成交；开盘超买点 5% 放弃（追高上限，`--chase-cap-pct` 可调）
- **止损混合锚定**：`stop = max(买点×(1−末次收缩深度×1.2), 成交价×0.93)`（深度项夹 3%–10%）；
  跳空高开成交后用 `stop_for_fill(成交价, depth, pivot)` 重算，勿用计划参考值
  （2026-12-07 历史回测 8 变体验证：buy-stop 入场 + 混合锚定止损最优——
  全样本 +0.293R t=3.12、RISK_ON +0.573R t=2.98，
  见 docs/superpowers/specs/2026-12-04-ashare-signal-backtest-conclusion.md §8）
- 只计划距买点 −2%～+8% 的候选
- 股数 = 风险预算 / 每股风险，向下取 100 股整手；再受
  min(用户仓位上限, 闸门 position_cap_pct) 约束
- 目标 = 2R / 3R

## Output

`reports/ashare_breakout_plans_YYYYMMDD.md / .json`：买点、止损、股数、市值、
风险额、2R/3R、限制来源；头部含闸门状态。

## Resources

- `references/methodology.md` — 止损宽度、仓位规则与 A 股约束
