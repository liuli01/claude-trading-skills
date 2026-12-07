# A股 CANSLIM-lite 设计（ashare-canslim-lite）

> 日期：2026-12-02。移植路线图第 5 项（闸门✅ → Stockbee✅ → 下跌时长✅ → 分红✅ → CANSLIM）。

## 目标

移植美股 `canslim-screener` 到 A 股。美股版依赖 FMP 的季度/年度财报与机构持仓；
A 股版基于 akshare 业绩报表做 **CANSLIM-lite**：保留 C/A/N/S/L/M 六维，
I（机构持仓）因无稳定免费 13F 等价数据**不计分**（报告中标注）。

## 数据源（今日已探测验证）

- `ak.stock_yjbb_em(date="YYYYMMDD")`：5800+ 只，列含
  `股票代码/股票简称/每股收益/营业总收入-同比增长/净利润-同比增长/净资产收益率/销售毛利率/所处行业`
  - 当期报告：latest_report_date(today) 推最近已披露季度末
  - 年度报告：上年 12-31（提供 A 维度）
- 本地 data_layer 快照：price / high_52w / turnover_rate / float_mv_yi
- 本地 data_layer 日线：120 日相对强度（个股涨幅 − 沪深300 涨幅）
- `data/ashare/market_gate.json`：M 维度直接对接闸门 level

## 评分（合计 100，I 不计分故各项最高：C20 A20 N15 S15 L15 M15）

| 维度 | 规则 |
|---|---|
| C 当季盈利 | 净利润同比 ≥25%→20；≥15%→12；≥0→5；<0→0 |
| A 年度盈利 | 上年年报净利润同比 ≥25%→20；≥15%→12；≥0→5；<0→0 |
| N 新高 | 距 52 周高 ≤5%→15；≤15%→10；≤25%→5；else 0 |
| S 供需 | 换手率 2%–10%→15；1%–2% 或 10%–15%→8；else 3 |
| L 龙头 | RS 分位 ≥80→15；≥60→10；≥40→5；else 0 |
| M 大盘 | gate NORMAL→15；CAUTION→8；HIGH/SEVERE→0 |

等级：A ≥70；B ≥55；C ≥40；D <40。M 为 0 时（HIGH/SEVERE）等级强制降一档。

## 架构

```
skills/ashare-canslim-lite/
├── SKILL.md
├── requirements.txt          # pandas, numpy, akshare
├── references/methodology.md
└── scripts/
    ├── canslim_score.py      # 纯评分 + RS 分位 + yjbb 解析 + 报告期推断
    ├── screen_canslim.py     # CLI：fixture/在线双模式，闸门感知
    └── tests/
```

- 在线：快照粗筛（非ST、价 3–300、流通市值≥30亿、换手≥0.5%）→ 按净利润同比降序取
  `--max-candidates`（默认 300）→ 补日线缓存 → 评分
- fixture：`--fixture-dir` 含 `fundamentals.csv`、`annual.csv`、`snapshot.csv`、
  `bars/<code>.csv` 与 `bars/_benchmark.csv`
- 输出：`reports/ashare_canslim_YYYYMMDD.md/.json`

## 错误惯例

stderr 报错、exit 2 + requirements.txt（akshare 缺失）、网络异常跳过个股不中断。
