---
name: ashare-pair-trade
description: A股配对交易筛选：本地日线两两检验对数价格相关性（默认≥0.7）、协整（简化 ADF）、价差 z 分与半衰期，输出可交易配对与 LONG/SHORT_SPREAD 信号；支持单对深度分析。Use when the user asks about A股配对交易、统计套利、价差回归、协整选对.
---

# A股配对交易（ashare-pair-trade）

移植自美股技能 `pair-trade-screener`。美股版按板块分组，A股版因东财板块接口
不稳定，改为在整个流动性池内两两筛选（报告中提示跨行业配对需人工复核）。

## When to Use

- 找统计套利候选：高相关 + 协整 + 半衰期适中（0.5–60 个交易日）
- 单对深度分析：已有候选对时看 β、价差 z 分与信号
- 闸门 CAUTION 时的中性策略补充（配对交易不依赖单边方向）

## Script Usage

```bash
# 在线筛选：流动性池（非ST、流通市值≥50亿、换手≥1%）前 250 只
python3 skills/ashare-pair-trade/scripts/find_pairs.py --output-dir reports/

# 单对深度分析
python3 skills/ashare-pair-trade/scripts/find_pairs.py --analyze 601398 601288

# 调整阈值 / 离线 fixture
python3 skills/ashare-pair-trade/scripts/find_pairs.py --min-corr 0.8 --max-half-life 30
python3 skills/ashare-pair-trade/scripts/find_pairs.py --fixture-dir <dir> --output-dir <dir>
```

## Method

1. 价差 = ln(A) − β·ln(B)，β 为 OLS 估计。
2. 筛选：对数价格相关 ≥ `--min-corr`（默认 0.7）→ 简化 ADF（滞后 0 期，阈值 −3.0）
   通过 → 半衰期 ∈ [0.5, 60] 个交易日。
3. 信号：价差 z ≥ +2 → SHORT_SPREAD（空 A 多 B）；z ≤ −2 → LONG_SPREAD；否则 NEUTRAL。
4. 报告按 |z| 降序，头部含市场闸门状态。

## Output

`reports/ashare_pairs_YYYYMMDD.md / .json`：A/B、相关性、β、价差 z、半衰期、ADF t、信号。

## Resources

- `references/methodology.md` — 数学定义、阈值依据与 A 股适配局限
