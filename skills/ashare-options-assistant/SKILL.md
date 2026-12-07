---
name: ashare-options-assistant
description: A股 ETF 期权助手（简化版）：QVIX 隐含波动率分位/regime + 50ETF 期权链 ATM 跨式成本与盈亏平衡（按 put-call parity 识别 ATM，不依赖标的现价）。Use when the user asks about 期权波动率、QVIX、跨式策略、ETF期权、隐含波动率.
---

# A股 ETF 期权助手（ashare-options-assistant）

移植自美股 `options-strategy-advisor` 的简化版。美股版有完整期权链与 Greeks；
A 股版先做两件最有价值的事：**QVIX 波动率 regime** 与 **ATM 跨式成本**。

## When to Use

- 判断当前期权隐含波动率处于历史什么位置（低波/正常/高波/极端）
- 计算 50ETF 期权 ATM 跨式的成本、盈亏平衡与最大亏损
- 与 `ashare-futures-crowding` 交叉：QVIX 极端 + 期货深贴水 → 指数级恐慌拥挤

## Script Usage

```bash
python3 skills/ashare-options-assistant/scripts/options_assistant.py --output-dir reports/

# 离线 fixture（chain.csv + qvix_*.csv）
python3 skills/ashare-options-assistant/scripts/options_assistant.py \
  --fixture-dir <dir> --output-dir <dir>
```

## Data

- **QVIX**：`index_option_50etf_qvix` / `300etf` / `500etf` / `cyb` / `kcb`，
  每个约 2853 个交易日的隐含波动率指数。
- **期权链**：`option_finance_board(symbol="华夏上证50ETF期权", end_month="YYMM")`，
  含 当前价/行权价（注意：行权价列可能错位，本技能从合约代码末尾 5 位解析，
  如 `510050C2612A02800` → 2.800）。

## Method

- QVIX 分位（250 日）：<25 LOW；<75 NORMAL；<90 HIGH；≥90 EXTREME。
- ATM 识别：同一行权价 |call − put| 最小者（put-call parity）。
- 跨式成本 = ATM call + put；盈亏平衡 = strike ± 成本；隐含远期 = strike + call − put。
- 最大亏损 = 跨式成本（每份合约）。

## Output

`reports/ashare_options_assistant_YYYYMMDD.md / .json`：QVIX regime 表 +
50ETF 期权链 ATM 跨式分析；接口拒连时优雅降级。

## Resources

- `references/methodology.md` — QVIX 口径、ATM 识别与局限
