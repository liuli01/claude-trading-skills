---
name: ashare-contrarian-gate
description: A股逆向闸门：消费「利好不涨」报告，用事件后价格行为（跌破MA20且MA20下行/事件后新高）合成 READY/WATCH/REJECT 逆向布局状态。Use when the user asks about 逆向布局、利好不涨确认、contrarian setup、情绪顶确认.
---

# A股逆向闸门（ashare-contrarian-gate）

移植自美股 `contrarian-setup-gate`（Shapiro 逆向方法第 3 步的 A 股简化）。
美股版综合拥挤度、新闻失败与价格行为；A 股版在「利好不涨」信号之上叠加价格行为确认。

## When to Use

- 把"利好不涨"信号转成可执行的状态（只观察、等待确认、放弃）
- 逆向布局前的最后一道检查：市场是否真的开始定价下行
- 与闸门联动：市场 CAUTION 时逆向信号更值得跟踪

## Prerequisites

先运行 `ashare-news-reaction-failure` 生成
`reports/ashare_news_failure_*.json`。

## Script Usage

```bash
python3 skills/ashare-contrarian-gate/scripts/build_contrarian_gate.py --output-dir reports/

# 指定报告 / 离线 fixture
python3 skills/ashare-contrarian-gate/scripts/build_contrarian_gate.py \
  --input reports/ashare_news_failure_20261202.json
python3 skills/ashare-contrarian-gate/scripts/build_contrarian_gate.py \
  --fixture-dir <dir> --input <json> --output-dir <dir>
```

## Method

| 状态 | 条件 |
|---|---|
| **READY** | 信号 A/B 级，且现价 < MA20、MA20 下行（走弱确认） |
| **WATCH** | 信号 A/B 级，但价格尚未走弱 |
| **REJECT** | 事件后创新高（市场消化了反应），或信号 C 级 |

## Output

`reports/ashare_contrarian_gate_YYYYMMDD.md / .json`：按 READY → WATCH → REJECT 排序，
含低于 MA20、MA20 下行、事件后新高三个确认位。

## Resources

- `references/methodology.md` — 状态机定义、与美股版的差异与局限
