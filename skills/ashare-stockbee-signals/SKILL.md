---
name: ashare-stockbee-signals
description: A股 Stockbee 信号筛选：动量爆发（4%突破/实体突破/区间扩张）+ 衰竭锤子（下穿回收+长下影反转），闸门感知。Use when the user asks about A股启动信号、动量爆发、衰竭锤子、Stockbee买点、当日突破信号.
---

# A股 Stockbee 信号（ashare-stockbee-signals）

移植自美股技能 `stockbee-momentum-burst-screener` + `stockbee-exhaustion-hammer-screener`，
数据源复用本地 `scripts/ashare/data_layer.py`（腾讯快照 + 东财/腾讯日线缓存），无 API key。

## When to Use

- 寻找**当日启动**的顺势买点（动量爆发：4%突破/区间扩张/实体突破）
- 寻找**回调衰竭**的反转买点（衰竭锤子：下穿回收 + 长下影）
- 与市场闸门（ashare-market-gate）联动：SEVERE 降级、HIGH 警告

## Core Workflow

1. 快照粗筛（非ST、3-300元、流通市值≥20亿、换手率≥0.5%），按换手率取前 400 只
2. 日线缓存逐只评估两种信号（评分 + A/B/C/D 评级）
3. 闸门感知：SEVERE → 全部信号降级"禁止开仓"；HIGH → 警告标记
4. 合并报告 `reports/ashare_stockbee_YYYYMMDD.md / .json`

## Script Usage

```bash
# 全市场扫描（两种信号）
python3 skills/ashare-stockbee-signals/scripts/screen_stockbee.py --output-dir reports/

# 只跑一种信号 / 指定代码调试 / 离线 fixture
python3 skills/ashare-stockbee-signals/scripts/screen_stockbee.py --type burst
python3 skills/ashare-stockbee-signals/scripts/screen_stockbee.py --codes 600001 002194
python3 skills/ashare-stockbee-signals/scripts/screen_stockbee.py --fixture-dir <dir> --no-gate
```

## 信号规则速览

**动量爆发**：4% 放量突破 / 实体涨幅 ≥3%（美股 dollar breakout 的A股换算）/
当日振幅 > 前3日最大且前日涨幅 ≤2% / 成交额 ≥1亿（东财源可用时）。
否决：近5日 ≤-4% 崩溃日、收盘位置 <50%、止损距离（当日低点）>10%。

**衰竭锤子**：40 日内高点回撤 6%-35%；下穿前 5 日最低点并回收其上；
下影 ≥40% 振幅、上影 ≤35%、下影/实体 ≥1.5；收盘位置 ≥50%；量比（20日均量）∈[0.5, 2.0]。

## Resources

- `references/methodology.md` — 两种信号的方法说明、A股换算表、评分构成
