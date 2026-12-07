---
name: ashare-episodic-pivot
description: A股事件驱动突破（Episodic Pivot）：扫描近几个交易日的跳空≥3%、涨幅≥4%、量比≥2.5、事件前 20 日区间≤20% 的突破日，五因子评分 A/B/C 分级。Use when the user asks about 事件驱动突破、Episodic Pivot、跳空放量突破、突发事件行情.
---

# A股事件驱动突破（ashare-episodic-pivot）

移植自美股 `stockbee-episodic-pivot-analyzer`。美股版依赖新闻/催化剂文本；
A 股版用盘面特征近似（跳空 + 放量 + 底部紧致），催化剂如需确认再用新闻搜索。

## When to Use

- 捕捉"底部横盘后跳空放量"的事件驱动突破日
- 与 Stockbee 动量爆发互补：EP 强调"事件 + 突破 + 之前有底座"
- 闸门 NORMAL/CAUTION 时作为短线观察池

## Script Usage

```bash
# 在线：近 5 个交易日（默认）
python3 skills/ashare-episodic-pivot/scripts/screen_episodic_pivots.py --output-dir reports/

# 放宽/收紧
python3 skills/ashare-episodic-pivot/scripts/screen_episodic_pivots.py \
  --lookback-days 3 --min-gap 4 --min-volume 3.0

# 离线 fixture
python3 skills/ashare-episodic-pivot/scripts/screen_episodic_pivots.py \
  --fixture-dir <dir> --meta-file <csv> --output-dir <dir>
```

## Method

判定：跳空 ≥3%、当日涨幅 ≥4%、量比 ≥2.5、事件前 20 日区间 ≤20%。

评分（0-100）：跳空 30 + 量能 25 + 当日涨幅 20 + 底部紧致度 15 + 收盘强度 10。
等级：A ≥75；B ≥55；C <55。

## Output

`reports/ashare_ep_YYYYMMDD.md / .json`：按总分降序，含日期、跳空、涨幅、量比、
前区间、收盘位置；头部含闸门状态。

## Resources

- `references/methodology.md` — 判定规则、评分与与 Stockbee 的分工
