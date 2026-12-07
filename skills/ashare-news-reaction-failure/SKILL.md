---
name: ashare-news-reaction-failure
description: A股「利好不涨」检测：以业绩公告（净利同比≥门槛）为事件，用事件前 60 日涨幅作拥挤度代理，识别公告后跑输基准的利好不涨信号并评分 A/B/C。Use when the user asks about 利好不涨、逆向信号、news reaction failure、拥挤交易.
---

# A股「利好不涨」检测（ashare-news-reaction-failure）

移植自美股 `news-reaction-failure-analyzer`（Jason Shapiro 逆向方法第 2 步）。
美股版需要 COT 拥挤度；A 股没有对应数据，用「事件前涨幅」作拥挤度代理。

## When to Use

- 找"股价已大涨、利好落地却不涨反跌"的标的（情绪见顶的早期信号）
- 与 `ashare-earnings-reaction` 互补：一个看反应强度，一个看反应失败
- 输出供 `ashare-contrarian-gate` 做价格行为确认

## Script Usage

```bash
# 近 10 天公告事件，净利同比 ≥30%
python3 skills/ashare-news-reaction-failure/scripts/detect_news_failure.py \
  --output-dir reports/

# 扩大窗口 / 样本
python3 skills/ashare-news-reaction-failure/scripts/detect_news_failure.py \
  --lookback-days 45 --max-candidates 80

# 离线 fixture
python3 skills/ashare-news-reaction-failure/scripts/detect_news_failure.py \
  --fixture-dir <dir> --output-dir <dir>
```

## Method

1. 事件 = 业绩公告日后的首个交易日；利好程度 = 净利同比。
2. 拥挤度代理 = 事件前 60 日涨幅（≥20% 视为拥挤）。
3. 反应 = 事件日涨幅 − 沪深300 同日涨幅（超额）。
4. 利好不涨 = 拥挤 且 超额 ≤0。
5. 评分：拥挤度 40 + 反应不足 40 + 阴线 20；A ≥70，B ≥55，C <55。

## Output

`reports/ashare_news_failure_YYYYMMDD.md / .json`：命中标的与中间值
（前 60 日涨幅、当日涨幅、基准涨幅、超额、是否阴线）。

## Resources

- `references/methodology.md` — 代理指标依据、与美股版的差异与局限
