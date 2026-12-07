---
name: ashare-kanchi-dividend-sop
description: A股 Kanchi 红利 SOP：五步评分（股息率门槛/连续分红/质量/估值/回调买点），输出 PASS/WAIT_ENTRY/REVIEW/REJECT 档位与买点价，可直接消费分红筛选器输出。Use when the user asks about かんち式配当投資、红利股深度筛选、股息投资 SOP、红利买点.
---

# A股 Kanchi 红利 SOP（ashare-kanchi-dividend-sop）

移植自美股 `kanchi-dividend-sop`。美股版依赖 FMP 的 5 年平均股息率与复杂除权处理；
A 股版用分红明细 + yjbb 财务 + 快照价格实现同样的五步决策，简化历史收益率窗口。

## When to Use

- 对分红筛选器结果做深度"可买/等待/复核/淘汰"分级
- 计算回调买点（历史平均股息率 + alpha 反推）
- 为复盘监控（ashare-kanchi-dividend-review-monitor）准备初始持仓清单

## Prerequisites

建议先运行 `ashare-dividend-screener` 生成候选：
`reports/ashare_dividend_*.json`（candidates[] 含 code/name/price）。

## Script Usage

```bash
# 从分红筛选器输出评估（默认股息率门槛 3%）
python3 skills/ashare-kanchi-dividend-sop/scripts/build_sop_plan.py \
  --input reports/ashare_dividend_20261202.json --output-dir reports/

# 指定代码 / 调整门槛与买点 alpha
python3 skills/ashare-kanchi-dividend-sop/scripts/build_sop_plan.py \
  --codes 601398 600900 --yield-floor 3.5 --alpha-pp 0.8

# 离线 fixture（snapshot/fundamentals/divs/bars）
python3 skills/ashare-kanchi-dividend-sop/scripts/build_sop_plan.py \
  --fixture-dir <dir> --output-dir <dir>
```

## Five Steps

| 步骤 | 规则 |
|---|---|
| S1 收益门槛 | 最新年度股息率 ≥ `--yield-floor`（默认 3%） |
| S2 可持续性 | 连续分红 ≥3 年，且最近一年 DPS ≥ 上年 ×0.9 |
| S3 质量 | ROE ≥10%、EPS >0、每股经营现金流 >0 |
| S4 估值 | PER×PBR ≤22.5 且 派息率 ≤0.8 |
| S5 回调买点 | 现价 ≤ 买点；买点 = 最新DPS / (历史平均股息率 + `--alpha-pp`) |

档位：S1–S3 任一失败 → **REJECT**；S4 失败 → **REVIEW**；S5 失败 → **WAIT_ENTRY**；全过 → **PASS**。

## Output

`reports/ashare_kanchi_sop_YYYYMMDD.md / .json`：五步打勾、档位、买点价；头部含闸门状态。

## Resources

- `references/methodology.md` — 五步阈值依据、历史收益率近似与局限
