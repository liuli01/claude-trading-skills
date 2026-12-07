---
name: ashare-mover-study
description: A股涨停研究：按板别（主板10%/创业板科创板20%/北交所30%）识别近 120 个交易日的涨停事件，统计次日跳空、次日收益、5 日最大与收盘涨幅，并按市值分层对比。Use when the user asks about 涨停复盘、涨停后走势、连板统计、mover study.
---

# A股涨停研究（ashare-mover-study）

移植自美股技能 `stockbee-20pct-study` 的思路：用事件统计校准"大波动之后通常怎么走"的预期。
A 股没有 20% 单日自由波动（涨跌停制度），因此改为**涨停事件研究**。

## When to Use

- 复盘涨停后次日/5日的平均表现（胜率、跳空、最大涨幅）
- 对比主板 10cm 与双创 20cm 的涨停后行为差异
- 为短线策略设定合理预期（涨停追高的历史胜率基线）

## Script Usage

```bash
# 在线：按成交额取前 200 只活跃股，扫描近 120 个交易日的涨停
python3 skills/ashare-mover-study/scripts/study_movers.py --output-dir reports/

# 自定义样本量 / 回看窗口
python3 skills/ashare-mover-study/scripts/study_movers.py --max-stocks 500 --lookback 250

# 离线 fixture
python3 skills/ashare-mover-study/scripts/study_movers.py \
  --fixture-dir <dir> --meta-file <csv> --output-dir <dir>
```

## Method

1. 板别涨停幅度：主板（含 000/001/002/600/601/603/605）10%、创业板/科创板（300/301/688）20%、
   北交所（43/83/87/92）30%；容差 0.3%（涨停价四舍五入）。
2. 事件：收盘涨幅达到板别涨停幅度即记一次涨停。
3. 事件后统计：次日开盘跳空、次日收盘收益、未来 5 个交易日最大涨幅与期末收益。
4. 分组：板别 + 市值分层（small <50亿 / mid 50–200亿 / large ≥200亿）。
5. 输出按板别与市值分层的胜率/均值表 + 最近 20 条事件明细。

## Output

`reports/ashare_movers_YYYYMMDD.md / .json`：分组统计与事件明细；头部含闸门状态。

## Resources

- `references/methodology.md` — 判定规则、统计口径与样本偏差说明
