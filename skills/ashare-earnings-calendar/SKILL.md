---
name: ashare-earnings-calendar
description: A股财报日历：巨潮披露日历给出逐只预约/变更/实际披露日期，按窗口列出披露日程；一季报/三季报按法定截止日提示。Use when the user asks about A股财报日历、什么时候出业绩、预约披露日期.
---

# A股财报日历（ashare-earnings-calendar）

移植自美股 `earnings-calendar`。美股版用 FMP 的财报日历；A 股版用巨潮披露日历
（`stock_report_disclosure`，支持年报/半年报的逐只预约日期）。

## When to Use

- 查某只股票或某行业什么时候披露财报
- 财报季前规划：哪些股票集中在同一周披露
- 判断"这一期是否已开始预约"（次年 1 月前通常查不到）

## Script Usage

```bash
# 默认：自动推断下一披露期 + 未来 60 天窗口
python3 skills/ashare-earnings-calendar/scripts/earnings_calendar.py --output-dir reports/

# 指定报告期与窗口
python3 skills/ashare-earnings-calendar/scripts/earnings_calendar.py \
  --period-label 2025年报 --from 2026-03-01 --to 2026-04-30

# 离线 fixture
python3 skills/ashare-earnings-calendar/scripts/earnings_calendar.py \
  --fixture-file disclosure.csv --period-label 2025年报 --from ... --to ...
```

## Method

- 下一披露期推断：按年报（04-30）/半年报（08-31）/三季报（10-31）截止日顺推
- 年报/半年报：巨潮逐只预约日，取「实际披露 > 三次变更 > 二次变更 > 初次变更 > 首次预约」
- 一季报/三季报：无逐只预约接口，只给法定截止日
- 输出按有效披露日分组；状态分「预约/已披露」

## Output

`reports/ashare_earnings_calendar_YYYYMMDD.md / .json`：报告期、截止日、窗口内
每日披露公司列表（每天最多 30 家，余下从略）。

## Resources

- `references/methodology.md` — 数据源、日期优先级与局限
