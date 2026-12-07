# A股分红筛选器设计（ashare-dividend-screener）

> 日期：2026-12-02。移植路线图第 4 项（闸门✅ → Stockbee✅ → 下跌时长✅ → 分红）。

## 目标

移植美股 `value-dividend-screener` 到 A 股：找出**连续多年稳定分红、股息率达标、分红不缩水**的标的。

## 数据源（今日已探测验证）

- 分红明细：`ak.stock_history_dividend_detail(symbol, indicator="分红")`
  列：`公告日期, 送股, 转增, 派息, 进度, 除权除息日, 股权登记日, 红股上市日`
  - `派息` = 每 10 股派息（元，税前）；每股分红 = 派息/10
  - 只计入 `进度=实施` 且 `除权除息日` 非空的行
  - 年度归属按 `除权除息日` 日历年
- 价格/市值/PE/PB：本地 data_layer 快照（腾讯接口）
- 市场闸门状态（可选）：`--gate-file`，沿用 stockbee 的 gate header 模式

## 指标

| 指标 | 定义 |
|---|---|
| `dividend_years` | 有分红记录的日历年数 |
| `streak` | 从最近一个完整分红年往前数的连续分红年数（当年未到除息期不中断计数） |
| `dps_latest` | 最近分红年每股分红（派息合计/10） |
| `growth_pct` | dps_latest 相对上一分红年的增长率 |
| `yield_pct` | dps_latest / 现价 ×100 |

## 筛选与分级

默认参数（CLI 可调）：

- `--min-yield 2.0`（A 股股息率 ≥2% 起步）
- `--min-streak 3`（连续 ≥3 年分红）
- `--min-growth -100`（默认不限制增长率，仅展示）

分级：A = yield≥4 且 streak≥5 且 growth>0；B = yield≥3 且 streak≥3；C = 其余通过筛选者。

## 架构（沿用已建模式）

```
skills/ashare-dividend-screener/
├── SKILL.md
├── requirements.txt          # pandas, akshare
├── references/methodology.md
└── scripts/
    ├── dividend_analyzer.py  # 纯解析+指标（可单测）
    ├── screen_dividends.py   # CLI：fixture/在线双模式，分红缓存
    └── tests/
```

- 在线模式：快照粗筛（非 ST、价 3–300、float_mv≥50亿）→ 取样 `--max-candidates`（默认 200，按 float_mv 降序，大盘股优先）→ 逐只拉分红明细（本地缓存 `data/ashare/dividends/<code>.csv`，7 天新鲜期）
- fixture 模式：`--fixture-dir`（<code>.csv 分红明细）+ `--meta-file`（快照 CSV）
- 输出：`reports/ashare_dividend_YYYYMMDD.md/.json`，A/B/C 分级表 + gate header

## 错误惯例

stderr 报错、exit 2 + requirements.txt 提示（akshare 缺失）、网络 timeout。
