---
name: ashare-dividend-screener
description: A股分红筛选器：akshare 分红明细聚合年度每股分红，筛选连续多年分红（默认≥3年）且股息率达标（默认≥2%）的标的，A/B/C 分级并附带市场闸门状态。Use when the user asks about A股分红股、高股息选股、股息率筛选、连续分红标的.
---

# A股分红筛选器（ashare-dividend-screener）

移植自美股技能 `value-dividend-screener`。回答"哪些 A 股连续多年稳定分红且股息率达标"——
用分红明细历史验证分红持续性，替代美股版的股息率+派息率静态筛选（A 股派息率接口不稳定）。

## When to Use

- 构建高股息防守组合（配合市场闸门 HIGH/SEVERE 时的降仓信号）
- 验证个股分红持续性：连续年数、是否缩水、股息率是否达标
- 对比候选的股息率/连续分红年数/增长率

## Script Usage

```bash
# 在线模式：快照粗筛（非ST、价3-300、流通市值≥50亿）→ 前 200 只按市值降序逐只拉分红明细（缓存 7 天）
python3 skills/ashare-dividend-screener/scripts/screen_dividends.py --output-dir reports/

# 自定义阈值 / 强制刷新缓存 / 指定代码
python3 skills/ashare-dividend-screener/scripts/screen_dividends.py --min-yield 3.0 --min-streak 5
python3 skills/ashare-dividend-screener/scripts/screen_dividends.py --refresh --codes 600519 601398

# 离线 fixture
python3 skills/ashare-dividend-screener/scripts/screen_dividends.py \
  --fixture-dir <dir> --meta-file <csv> --output-dir <dir>
```

## Method

1. 分红明细（`ak.stock_history_dividend_detail`）只计「实施」且除权除息日非空的行，
   按除权除息日所在日历年聚合每股分红（派息/10）。
2. 指标：连续分红年数 streak（容忍当年未到除息期）、最近年度每股分红、
   同比 growth%、股息率 = 每股分红/现价。
3. 筛选：streak ≥ `--min-streak`（默认 3）且 yield ≥ `--min-yield`（默认 2%）。
4. 分级：A = yield≥4% 且 streak≥5 且增长>0；B = yield≥3% 且 streak≥3；C = 其余通过者。
5. 可选读取市场闸门状态（`--gate-file`，缺省自动找 `data/ashare/market_gate.json`），
   在报告头部提示当前新仓上限。

## Output

`reports/ashare_dividend_YYYYMMDD.md / .json`：入选候选按股息率降序，
含现价、股息率、连续年数、每股分红、增长率、评级，头部含闸门状态行。

## Resources

- `references/methodology.md` — 指标定义与 A 股适配差异
