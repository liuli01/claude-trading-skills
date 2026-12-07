---
name: ashare-institutional-flow
description: A股机构流向：近N天龙虎榜机构净买额占比 + 最新季度机构持股比例变化 + 股东户数变化，加权评分 STRONG/NEUTRAL/WEAK，识别机构吸筹标的。Use when the user asks about 机构资金、龙虎榜、机构持股、筹码集中、主力吸筹.
---

# A股机构流向（ashare-institutional-flow）

移植自美股 `institutional-flow-tracker`（13F 机构持仓）。A 股没有等价的免费 13F，
用三个实测可用的国内信号合成：

1. **龙虎榜机构净买**（日，`stock_lhb_jgmmttj_em`）：机构净买额占总成交额比。
2. **机构持股比例变化**（季，`stock_institute_hold`）：最新季度持股比例增幅（pp）。
3. **股东户数变化**（季，`stock_zh_a_gdhs`）：户数下降 = 筹码集中。

> 北向个股持股数据自 2024-08-16 起停止公布，不可用作实时源。

## When to Use

- 找机构席位连续净买入、且基金/机构季度增持、户数同步下降的标的
- 与 `ashare-news-reaction-failure` 的逆向信号交叉（机构吸筹 vs 利好不涨）
- 财报季/季度调仓后的机构动向复盘

## Script Usage

```bash
# 近 30 天龙虎榜 + 最新季度机构持股 + 最新户数
python3 skills/ashare-institutional-flow/scripts/detect_institutional_flow.py \
  --days 30 --top 50 --output-dir reports/

# 离线 fixture（lhb/institute/holders CSV）
python3 skills/ashare-institutional-flow/scripts/detect_institutional_flow.py \
  --fixture-dir <dir> --output-dir <dir>
```

## Scoring

| 成分 | 权重 | 规则 |
|---|---|---|
| 龙虎榜机构净买占比 | 40 | ≥2%→40；≥1%→30；>0→15；净卖→0 |
| 机构持股比例增幅 | 30 | ≥1.2pp→30；≥0.5→20；≥0.14→10 |
| 股东户数增减比例 | 30 | ≤−12%→30；≤−6%→20；≤−2%→10 |

阈值按 2026Q3/Q4 实测分位校准（前 10%/30%/50%）。
缺失成分按可用权重归一；**单一成分封顶 60 分 / NEUTRAL**（证据不足）。

等级：STRONG ≥70；NEUTRAL ≥50；WEAK <50。ST/退市股自动剔除。

## Output

`reports/ashare_institutional_flow_YYYYMMDD.md / .json`：按分数降序，
含三项中间值与等级；头部含闸门状态。

## Resources

- `references/methodology.md` — 三信号设计、分位校准与局限
