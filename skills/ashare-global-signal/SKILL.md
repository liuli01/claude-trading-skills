---
name: ashare-global-signal
description: A股盘前外盘信号：美股隔夜（道指/标普/纳指）+ 日韩台早盘（日经225/首尔综合/台湾加权）涨跌与合成情绪 RISK_ON/SOFT_OFF/RISK_OFF/PANIC/SELL_BIAS/CAUTIOUS/NEUTRAL，作为 A股开盘前的背景板。Use when the user asks about 外盘、日韩、美股、隔夜、盘前、外围、亚太、全球市场对A股影响.
---

# A股盘前外盘信号（ashare-global-signal）

日韩比 A股开盘早约 1.5 小时，它们的早盘走势 + 美股隔夜是 A股开盘前最直接的
先导信号。本技能免费拉取外盘行情，合成情绪判断，作为 A股开盘决策的背景板。

## When to Use

- 盘前想快速了解"昨晚美股、今早日韩"对 A股开盘的指向
- 判断外围是 RISK_ON 还是 RISK_OFF、是否恐慌性补跌
- 叠加市场闸门：外盘只是背景，开仓决策仍看 A股自身闸门/FTD

## Script Usage

```bash
# 盘前运行（美股隔夜 + 日韩台早盘）
python3 skills/ashare-global-signal/scripts/global_signal.py --output-dir reports/

# 离线 fixture（<file>.csv：date,close；file ∈ DJI/SPX/IXIC/NKY/KOSPI/TWJQ）
python3 skills/ashare-global-signal/scripts/global_signal.py \
  --fixture-dir <dir> --output-dir <dir>
```

## 数据源（免费，无 API key）

- 美股三大指数：新浪 `index_us_stock_sina`（.DJI / .INX / .IXIC）
- 日韩台：新浪 `index_global_hist_sina`（中文键：日经225指数 / 首尔综合指数 / 中国台湾加权指数）
- 东财 EM 全球指数接口拒连，不依赖

## Signals

| 信号 | 含义 |
|---|---|
| 美股 RISK_ON / SOFT_OFF / RISK_OFF | 普涨 / 温和下跌 / 科技领跌或深跌 |
| 亚太 RISK_ON / NEUTRAL / SOFT / PANIC | 普涨 / 平盘 / 温和走弱 / 任一大跌（≤-1.5%） |
| 合成 RISK_ON / NEUTRAL / CAUTIOUS / SELL_BIAS | 双强 / 中性 / 美股弱叠加亚太软 / 亚太恐慌 |

## Output

`reports/ashare_global_signal_YYYYMMDD.md / .json`：美股隔夜表 + 亚太早盘表 + 合成信号。

## Resources

- `references/methodology.md` — 阈值定义、合成优先级与使用边界
