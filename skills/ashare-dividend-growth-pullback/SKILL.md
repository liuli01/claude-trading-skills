---
name: ashare-dividend-growth-pullback
description: A股红利成长回调筛选：分红 2 年 CAGR ≥10%、股息率 ≥1.5%、RSI14 ≤45 的回调标的，输出成长/股息/回调三维评分与等级。Use when the user asks about 红利成长股、分红增长、回调买入股息股、div growth pullback.
---

# A股红利成长回调（ashare-dividend-growth-pullback）

移植自美股 `dividend-growth-pullback-screener`。美股版要求分红年增长 ≥12%、
股息率 ≥1.5%、RSI ≤40；A 股版分红增速用 2 年 CAGR（≥10%）、RSI 阈值放宽到 45。

## When to Use

- 找"分红在成长、股价在回调"的红利股（区别于纯高股息的价值分红）
- 与 `ashare-dividend-screener` 搭配：前者偏成长性，后者偏静态股息率
- 闸门 CAUTION/HIGH 时的防守配置候选

## Script Usage

```bash
# 在线：大盘分红股取样（默认 150 只，按流通市值降序）
python3 skills/ashare-dividend-growth-pullback/scripts/screen_dividend_growth.py \
  --output-dir reports/

# 自定义阈值
python3 skills/ashare-dividend-growth-pullback/scripts/screen_dividend_growth.py \
  --min-growth 15 --min-yield 2.0 --max-rsi 40

# 离线 fixture（divs/ + bars/ + snapshot.csv）
python3 skills/ashare-dividend-growth-pullback/scripts/screen_dividend_growth.py \
  --fixture-dir <dir> --output-dir <dir>
```

## Scoring（0-100）

| 维度 | 分值 |
|---|---|
| 分红 CAGR | ≥25%→40；≥15%→30；≥10%→20 |
| 股息率 | ≥4%→30；≥3%→22；≥2%→15；≥1.5%→8 |
| 回调（RSI 越低越好） | ≤30→30；≤40→22；≤45→15；≤55→6 |

等级：A ≥75；B ≥60；C ≥45；D <45。

## Output

`reports/ashare_div_growth_YYYYMMDD.md / .json`：按总分降序，含分红 CAGR、股息率、
RSI、等级；头部含闸门状态。

## Resources

- `references/methodology.md` — 指标定义、Wilder RSI 与 A 股适配差异
