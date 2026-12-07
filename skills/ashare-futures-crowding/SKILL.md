---
name: ashare-futures-crowding
description: A股股指期货拥挤度（COT替代）：IF/IC/IH/IM 持仓量250日分位 + 基差 + QVIX分位，输出 EXTREME_FEAR/CROWDED_SHORT/CROWDED_LONG/NEUTRAL 指数级逆向信号。Use when the user asks about 股指期货持仓、基差、贴水升水、拥挤交易、COT替代.
---

# A股股指期货拥挤度（ashare-futures-crowding）

移植自美股 `cot-contrarian-detector`（CFTC COT）。A 股没有等价的持仓报告，
用股指期货的**持仓量分位 + 基差 + 波动率指数**构造拥挤度代理。

## When to Use

- 判断指数级别的多空拥挤（大幅贴水 + 高持仓 = 空头拥挤）
- 与个股级逆向（news-reaction-failure）互补：一个看指数、一个看个股
- 极端恐慌时（QVIX 分位 ≥90 且深贴水）寻找指数级逆向做多窗口

## Script Usage

```bash
python3 skills/ashare-futures-crowding/scripts/detect_futures_crowding.py \
  --output-dir reports/

# 离线 fixture（if/ic/ih/im.csv：date,futures_close,oi,spot_close,qvix）
python3 skills/ashare-futures-crowding/scripts/detect_futures_crowding.py \
  --fixture-dir <dir> --output-dir <dir>
```

## Contract Mapping

| 合约 | 现货 | QVIX |
|---|---|---|
| IF | 沪深300（sh000300） | 300ETF QVIX |
| IC | 中证500（sh000905） | 500ETF QVIX |
| IH | 上证50（sh000016） | 50ETF QVIX |
| IM | 中证1000（sh000852） | 1000指数 QVIX |

## Signals

| 信号 | 条件 |
|---|---|
| EXTREME_FEAR | QVIX 分位 ≥90 且 基差 ≤−1% |
| CROWDED_SHORT | 持仓分位 ≥80 且 基差 ≤−0.5% |
| CROWDED_LONG | 持仓分位 ≥80 且 基差 ≥+0.3% |
| NEUTRAL | 其余 |

拥挤分 = 0.5×OI分位 + 0.3×QVIX分位 + 0.2×min(|基差|×20, 100)。

## Output

`reports/ashare_futures_crowding_YYYYMMDD.md / .json`：四合约的基差/持仓分位/QVIX 分位/
拥挤分/信号与解读；头部含闸门状态。

## Resources

- `references/methodology.md` — 代理指标设计、实测示例与局限
