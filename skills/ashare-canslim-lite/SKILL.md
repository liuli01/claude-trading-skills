---
name: ashare-canslim-lite
description: A股 CANSLIM-lite 选股：akshare 业绩报表做 C（当季盈利）/A（年度盈利）/N（距52周高）/S（换手）/L（相对强度）五维评分，M 维度直接对接市场闸门并强制降档；I（机构）无免费数据不计分。Use when the user asks about A股成长股选股、CANSLIM、业绩增长筛选、相对强度选股.
---

# A股 CANSLIM-lite 选股（ashare-canslim-lite）

移植自美股技能 `canslim-screener`。美股版依赖 FMP 的季度/年度财报与机构持仓；
A股版保留 C/A/N/S/L/M 六维、去掉 I（机构），M 维度直接读市场闸门状态。

## When to Use

- 找"业绩加速 + 相对强度领先"的成长股候选
- 闸门 NORMAL/CAUTION 时产出候选池；HIGH/SEVERE 时等级强制降档提醒谨慎
- 按行业对比候选的盈利增速与 ROE

## Script Usage

```bash
# 在线模式（默认取当期已披露季报 + 上年年报）
python3 skills/ashare-canslim-lite/scripts/screen_canslim.py --output-dir reports/

# 放宽候选池 / 只看高总分 / 忽略闸门
python3 skills/ashare-canslim-lite/scripts/screen_canslim.py --max-candidates 500 --min-total 55
python3 skills/ashare-canslim-lite/scripts/screen_canslim.py --no-gate

# 保留亏损股（默认按 PE 剔除亏损与高估值标的）
python3 skills/ashare-canslim-lite/scripts/screen_canslim.py --include-loss-makers

# 放宽 PE 上限（默认 300，0 表示不设上限）
python3 skills/ashare-canslim-lite/scripts/screen_canslim.py --max-pe 0

# 只评分指定代码（跳过粗筛取样，适合午间/盘后核对观察名单）
python3 skills/ashare-canslim-lite/scripts/screen_canslim.py --codes 002065 300542 300075

# 离线 fixture
python3 skills/ashare-canslim-lite/scripts/screen_canslim.py --fixture-dir <dir> --output-dir <dir>
```

## Profitability Gate

默认剔除亏损股与极端高估值：优先用快照 `PE_TTM`，快照缺失时用年报 EPS 估算 PE；
`PE ≤ 0` 或无盈利数据的标的剔除，`PE > 300` 的也剔除（`--max-pe` 可调，0 表示不设上限）。
报告头分别标注两类剔除数量，候选表新增 PE 列。当季 EPS 为正不代表滚动盈利为正（低基数
或 Q4 大额亏损会让"净利同比 +30%"的股票实际 PE_TTM < 0），所以不能只看当季同比。
需要保留亏损股做对比时加 `--include-loss-makers`。

## Scoring（满分 100）

| 维度 | 规则 |
|---|---|
| C 当季盈利 20 | 净利同比 ≥25%→20；≥15%→12；≥0→5；<0→0 |
| A 年度盈利 20 | 上年年报净利同比同上 |
| N 新高 15 | 距 52 周高 ≤5%→15；≤15%→10；≤25%→5 |
| S 供需 15 | 换手率 2–10%→15；1–2% 或 10–15%→8；else 3 |
| L 龙头 15 | 120 日超额涨幅（对沪深300）分位 ≥80→15；≥60→10；≥40→5 |
| M 大盘 15 | 闸门 NORMAL→15；CAUTION→8；HIGH/SEVERE→0 且等级强制降一档 |

等级：A ≥70；B ≥55；C ≥40；D <40。I（机构）未计分（A股无稳定免费等价数据）。

## Output

`reports/ashare_canslim_YYYYMMDD.md / .json`：按总分降序，含六维分值、行业、
距 52 周高、净利同比；头部含闸门状态与财报期。

## Resources

- `references/methodology.md` — 评分规则、财报期推断（含披露滞后）与 A 股适配差异
