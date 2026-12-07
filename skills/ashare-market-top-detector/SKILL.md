---
name: ashare-market-top-detector
description: A股市场顶部风险检测：合成闸门 level、市场宽度、风格轮动与有效派发日数，输出 LOW/MEDIUM/HIGH/EXTREME 顶部风险与仓位建议。Use when the user asks about 市场顶部、见顶风险、要不要减仓、大盘风险.
---

# A股市场顶部风险检测（ashare-market-top-detector）

移植自美股 `market-top-detector`。美股版有 6 个成分；A 股版复用本地已验证的
三个报告（闸门、宽度、主题轮动）+ 闸门内的派发日计数，纯离线合成。

## When to Use

- 回答"现在是不是该减仓/离场"
- 闸门与宽度、轮动交叉验证后的总风险判断
- 周度复盘时的仓位纪律检查

## Prerequisites

先生成输入（缺省读取最新文件）：
- `data/ashare/market_gate.json`（ashare-market-gate）
- `reports/ashare_breadth_*.json`（ashare-breadth）
- `reports/ashare_themes_*.json`（ashare-theme-detector）

## Script Usage

```bash
# 默认读取最新输入
python3 skills/ashare-market-top-detector/scripts/detect_market_top.py --output-dir reports/

# 显式指定
python3 skills/ashare-market-top-detector/scripts/detect_market_top.py \
  --gate-file gate.json --breadth-file breadth.json --themes-file themes.json
```

## Scoring（0-100）

| 成分 | 分值 |
|---|---|
| 闸门 level | NORMAL 0 / CAUTION 20 / HIGH 40 / SEVERE 55 |
| 宽度分（逆向） | (70 − 宽度分) × 0.5，上限 35 |
| 风格轮动 | RISK_ON 0 / NEUTRAL 5 / RISK_OFF 15 |
| 派发日（三指数 d25 最大） | ≥5→20；≥3→12；≥1→5 |

等级：LOW <25 / MEDIUM 25-49 / HIGH 50-74 / EXTREME ≥75，附仓位建议。

## Output

`reports/ashare_market_top_YYYYMMDD.md / .json`：等级、分数、成分贡献与建议。

## Resources

- `references/methodology.md` — 成分与权重的设计依据、与闸门的关系
