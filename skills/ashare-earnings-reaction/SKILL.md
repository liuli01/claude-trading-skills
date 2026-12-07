---
name: ashare-earnings-reaction
description: A股财报后反应分析：用业绩报表公告日定位事件，按跳空 25%、财报前趋势 30%、量能放大 20%、MA200 15%、MA50 10% 五因子评分，A/B/C/D 分级。Use when the user asks about 财报后跳空、业绩超预期反应、财报行情、earnings reaction.
---

# A股财报后反应分析（ashare-earnings-reaction）

移植自美股 `earnings-trade-analyzer`。美股版用同一套 5 因子给财报后跳空股票打分；
A 股版因子保持一致，阈值按 A 股涨跌停与公告习惯调整（公告日后首个交易日为事件日）。

## When to Use

- 财报季筛选「跳空高开 + 趋势向上 + 放量」的强势反应股
- 对比候选的跳空幅度、财报前趋势与量能
- 与 PEAD-lite 配合：反应强（本技能 A/B 级）→ 看是否进入漂移阶段（PEAD BREAKOUT）

## Script Usage

```bash
# 在线：近 5 个自然日公告事件（默认跳空 ≥2%）
python3 skills/ashare-earnings-reaction/scripts/analyze_earnings_reactions.py --output-dir reports/

# 扩大窗口 / 放宽跳空
python3 skills/ashare-earnings-reaction/scripts/analyze_earnings_reactions.py \
  --lookback-days 10 --min-gap 1.0 --max-candidates 300

# 离线 fixture
python3 skills/ashare-earnings-reaction/scripts/analyze_earnings_reactions.py \
  --fixture-dir <dir> --output-dir <dir>
```

## Scoring（0-100）

| 因子 | 权重 | 规则（简） |
|---|---|---|
| 跳空 | 25% | ≥7%→100；≥5%→85；≥3%→70；≥1%→50；≥0→35 |
| 财报前趋势 | 30% | 20 日涨幅 ≥15%→100；≥10%→85；≥5%→70；≥0→50；≥−5%→30 |
| 量能放大 | 20% | 事件日量 / 前 20 日均量：≥3→100；≥2→85；≥1.5→70；≥1→50 |
| MA200 | 15% | 价在 MA200 上→100；否则 30 |
| MA50 | 10% | 价在 MA50 上→100；否则 40 |

等级：A ≥85；B ≥70；C ≥55；D <55。报告只列通过跳空与流动性过滤的候选。

## Output

`reports/ashare_earnings_reaction_YYYYMMDD.md / .json`：按总分降序，
含跳空%、趋势%、量比、MA 因子分、净利同比、公告日；头部含闸门状态。

## Resources

- `references/methodology.md` — 因子定义、A 股适配与与 PEAD 的分工
