---
name: ashare-macro-regime
description: A股宏观 Regime 检测：六因子投票（沪深300趋势、大小盘、成长价值、10Y国债利率、期限利差、量能），输出 RISK_ON/NEUTRAL/RISK_OFF 与风格建议。Use when the user asks about 宏观环境、risk on/off、风格切换、利率与股市、大小盘风格.
---

# A股宏观 Regime（ashare-macro-regime）

移植自美股 `macro-regime-detector`。美股版用 RSP/SPY、收益率曲线、信用利差等 6 个
跨资产比值；A 股版用本地指数与国债收益率构造六因子投票。

## When to Use

- 判断当前宏观环境偏进攻还是偏防守（月/季度级别）
- 闸门（日线派发/FTD）之上的"大方向"参考
- 风格判断：该偏成长/小盘，还是红利/低波

## Script Usage

```bash
python3 skills/ashare-macro-regime/scripts/detect_macro_regime.py --output-dir reports/

# 离线 fixture（csi300/csi1000/chinext/yields CSV）
python3 skills/ashare-macro-regime/scripts/detect_macro_regime.py \
  --fixture-dir <dir> --output-dir <dir>
```

## Factors

| 因子 | +1（进攻/宽松） | -1（防守/收紧） |
|---|---|---|
| 沪深300 趋势 | 收盘 > MA200 | 收盘 < MA200 |
| 大小盘 | 中证1000/沪深300 20日 ≥ +2% | ≤ −2% |
| 成长价值 | 创业板/沪深300 20日 ≥ +2% | ≤ −2% |
| 10Y 国债 | 20日下行 ≥10bp | 上行 ≥10bp |
| 期限利差 10Y−2Y | 20日走陡 ≥10bp | 走平 ≥10bp |
| 沪深300 量能 | 20日均额/120日均额 ≥1.1 | ≤0.9 |

合计 ≥3 → **RISK_ON**；≤−3 → **RISK_OFF**；其余 **NEUTRAL**。

## Output

`reports/ashare_macro_regime_YYYYMMDD.md / .json`：regime、得分、六因子明细与风格建议；
头部含闸门状态。

## Resources

- `references/methodology.md` — 因子定义、阈值与局限
