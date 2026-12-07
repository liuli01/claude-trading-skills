---
name: ashare-market-gate
description: A股市场总闸门：IBD 派发日监控 + 欧奈尔 FTD 跟进日检测，回答"现在能不能做"。跟踪上证指数/创业板指/科创50，输出 NORMAL/CAUTION/HIGH/SEVERE 闸门等级与新仓上限建议。Use when the user asks about A股大盘环境、市场总闸门、派发日、FTD跟进日、现在能不能开仓、市场风险等级.
---

# A股市场总闸门（ashare-market-gate）

移植自美股技能 `ibd-distribution-day-monitor` + `ftd-detector`，数据源换为
akshare（腾讯指数日线主源，东财兜底），无 API key。

## When to Use

- 开仓前判断市场环境总闸门（"现在能不能做"）
- 每日收盘后更新闸门状态，供动量筛选器/盯盘哨兵消费
- 监测底部反转信号（FTD 跟进日）与顶部风险累积（派发日聚集）

## Core Workflow

1. 拉取三指数日线（`data/ashare/index_bars/` 缓存，同日复用）
2. 每指数：派发日检测（跌≥0.2%放量，25日过期，反弹5%失效）→ d5/d15/d25 计数 → 风险分级
3. 每指数：FTD 状态机（回调≥3%+3连阴 → Day1 → 第4-10天放量大涨确认 → 失效/恢复跟踪）
4. 三指数合成总闸门等级 → 新仓上限（100/60/30/0%）
5. 输出中文报告 + 状态文件 `data/ashare/market_gate.json`

## Script Usage

```bash
# 每日收盘后运行（生成报告 + 状态文件）
python3 skills/ashare-market-gate/scripts/market_gate.py --output-dir reports/

# 强制刷新指数日线缓存
python3 skills/ashare-market-gate/scripts/market_gate.py --refresh

# 离线冒烟（fixture 目录含 sh000001.csv / sz399006.csv / sh000688.csv）
python3 skills/ashare-market-gate/scripts/market_gate.py --fixture-dir <dir>
```

## Integration

- `scripts/ashare/screen_momentum.py`：报告头部显示闸门等级；HIGH/SEVERE 时新买点降级警告；`--no-gate` 跳过
- `scripts/ashare/watch_positions.py`：闸门等级变化时输出 ALERT

## 参数（集中在代码常量，可直接调整）

- FTD 最小涨幅：上证 1.0% / 创业板 1.5% / 科创50 2.0%（`models.py` INDICES）
- 派发日：跌≥0.2%放量、25日过期、反弹5%失效（`distribution_day_tracker.py`）
- 风险分级阈值：d25≥3 CAUTION、d25≥5 或 d15≥3 或 d5≥2 HIGH、d25≥6 或 d15≥4 SEVERE、
  收盘<MA50 且 d25≥5 升级 SEVERE（`risk_classifier.py`）

## Resources

- `references/methodology.md` — IBD/欧奈尔方法说明与 A股适配差异
