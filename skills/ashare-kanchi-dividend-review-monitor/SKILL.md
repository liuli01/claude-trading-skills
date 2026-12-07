---
name: ashare-kanchi-dividend-review-monitor
description: A股 Kanchi 红利复盘监控：对持仓或 SOP 候选执行 T1 砍息/T2 股息率过低/T3 质量恶化/T4 破位/T5 披露缺失 五项触发检查，输出 OK/WARN/REVIEW 队列。Use when the user asks about 红利股复盘、持仓检查、分红风险监控、kanchi review.
---

# A股 Kanchi 红利复盘监控（ashare-kanchi-dividend-review-monitor）

移植自美股 `kanchi-dividend-review-monitor`。对已建仓或待建仓的红利股做定期体检，
把"需要人工复核"的标的强制推入队列。

## When to Use

- 每周/每月对红利持仓做一次机械检查（避免只看价格）
- Kanchi SOP 给出 PASS/WAIT_ENTRY 后，持续跟踪触发条件
- 财报季/分红季的异常筛查（砍息、利润转亏）

## Script Usage

```bash
# 监控持仓 CSV（code,name,cost,buy_price[,shares]）
python3 skills/ashare-kanchi-dividend-review-monitor/scripts/review_holdings.py \
  --holdings holdings.csv --yield-floor 3.0 --output-dir reports/

# 监控 Kanchi SOP 输出中的候选
python3 skills/ashare-kanchi-dividend-review-monitor/scripts/review_holdings.py \
  --input reports/ashare_kanchi_sop_20261202.json

# 离线 fixture
python3 skills/ashare-kanchi-dividend-review-monitor/scripts/review_holdings.py \
  --fixture-dir <dir> --holdings <csv>
```

## Triggers

| 触发 | 条件 | 严重度 |
|---|---|---|
| T1 砍息 | 最新年度 DPS < 上年 ×0.8 | REVIEW |
| T2 股息率过低 | 股息率 < 门槛 × 2/3（估值过高） | WARN |
| T3 质量恶化 | ROE <8% 或 EPS ≤0 | REVIEW |
| T4 破位 | 现价 < 买点 ×0.9 | REVIEW |
| T5 披露缺失 | 当期报告未找到 | WARN |

队列按 REVIEW → WARN → OK 排序，输出 md/json；头部含闸门状态。

## Output

`reports/ashare_kanchi_review_YYYYMMDD.md / .json`：每只标的的触发矩阵与严重度。

## Resources

- `references/methodology.md` — 触发阈值依据与处置建议
