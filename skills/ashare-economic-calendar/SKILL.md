---
name: ashare-economic-calendar
description: A股宏观日历：按惯例排期生成 PMI、CPI/PPI、进出口、金融数据、经济数据、LPR、GDP 的未来发布时间（遇周末顺延），可选附带最新已公布值。Use when the user asks about 宏观日历、数据发布时间、PMI/CPI/LPR 什么时候公布.
---

# A股宏观日历（ashare-economic-calendar）

移植自美股 `economic-calendar-fetcher`。美股版依赖 FMP 的经济日历接口；
A 股没有稳定的免费逐条日历，本技能用**确定性规则排期**生成未来发布日期，
并可选拉取最新已公布值。

## When to Use

- 规划宏观事件周的仓位（PMI/CPI/金融数据/LPR 前后）
- 查某个指标下一次公布的惯例日期
- 对照最新已公布值（PMI、CPI 同比、LPR、M2）

## Script Usage

```bash
# 默认窗口：今天起 30 天
python3 skills/ashare-economic-calendar/scripts/ashare_economic_calendar.py \
  --output-dir reports/

# 指定窗口 + 附带最新值
python3 skills/ashare-economic-calendar/scripts/ashare_economic_calendar.py \
  --from 2026-12-01 --to 2027-01-31 --with-values
```

## Schedule Rules（遇周末顺延到下一工作日）

| 指标 | 规则 |
|---|---|
| 官方PMI | 每月最后一天 09:30 |
| CPI/PPI | 每月 9 日 09:30 |
| 进出口 | 每月 8 日 11:00 |
| 金融数据（M2/社融） | 每月 12 日 16:00 |
| 工业增加值/社零/固投 | 每月 15 日 10:00 |
| LPR | 每月 20 日 09:15 |
| GDP | 1/4/7/10 月 17 日 10:00 |

## Output

`reports/ashare_econ_calendar_YYYYMMDD.md / .json`：日期、时间、指标、影响等级、
说明；`--with-values` 时附最新已公布值（取各接口最新期，降序返回会自动纠正）。

## Resources

- `references/methodology.md` — 规则来源、日期近似与局限
