---
name: ashare-breadth
description: A股市场宽度看板：MA20/MA50/MA200 上方占比、涨跌家数、52 周新高新低，合成 0-100 宽度分（STRONG/NEUTRAL/WEAK/PANIC），并与市场闸门交叉检查。Use when the user asks about A股市场宽度、多少股票在均线上方、涨跌家数、新高新低.
---

# A股市场宽度看板（ashare-breadth）

移植自美股技能 `market-breadth-analyzer` / `uptrend-analyzer` 的宽度思路。
美股版依赖 TraderMonty 的 CSV；A股版直接用本地全市场日线缓存计算，无外部数据源。

## When to Use

- 判断上涨/下跌的"内部质量"：指数涨了，但有多少股票在均线上方？
- 与市场闸门交叉验证：闸门 CAUTION 但宽度 STRONG（或反之）提示背离
- 复盘市场大底/大顶时的新高新低极端读数

## Script Usage

```bash
# 在线：流动性样本（默认 500 只，按流通市值降序，刷新日线）
python3 skills/ashare-breadth/scripts/breadth_dashboard.py --output-dir reports/

# 只读本地缓存（扫描全部已缓存个股，秒级）
python3 skills/ashare-breadth/scripts/breadth_dashboard.py --cached-only

# 离线 fixture
python3 skills/ashare-breadth/scripts/breadth_dashboard.py \
  --fixture-dir <dir> --output-dir <dir>
```

## Method

| 指标 | 定义 |
|---|---|
| MA20/50/200 上方占比 | 收盘价高于自身均线的成员占比 |
| 涨跌比 | 样本内上涨家数 / 下跌家数（按最后一根日线） |
| 52 周新高/新低 | 收盘 ≥ 近 250 根最高（或 ≤ 最低），平坦序列不计 |

宽度分（0-100）= MA20 15 + MA50 30 + MA200 25 + 涨跌比 15 + 新高新低 15。
等级：STRONG ≥75 / NEUTRAL ≥50 / WEAK ≥30 / PANIC <30。

## Output

`reports/ashare_breadth_YYYYMMDD.md / .json`：等级、宽度分、各指标数值与分值、
闸门交叉检查提示。

## Resources

- `references/methodology.md` — 指标定义、样本口径与局限
