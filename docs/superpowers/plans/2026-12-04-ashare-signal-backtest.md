# A 股信号源历史回测验证 — 实现计划

> 状态：设计已定，待实现。本文档 = brainstorming 的 design + writing-plans 的 plan（合并）。

## 1. 目标

用沪深300 × 近3年历史数据，**逐日重放本项目的三个信号源（动量 / Stockbee / VCP）**，统计每个信号源选出的股票在 T+1/T+5/T+10/T+20 的 forward 收益，对比同池等权基准，回答：

**这些信号源选出来的股票，是否真的跑赢"闭眼买沪深300平均"？（即是否存在选股 edge）**

## 2. 已确认的决策（来自用户问答）

| 决策项 | 选定 |
|---|---|
| 验证范围 | 信号源各自有效性（不做端到端交易回测、不做闸门分层、不做阈值校准） |
| 股票池 | 沪深300（今日成分） |
| 回测区间 | 近 3 年（腾讯源，联网拉取） |
| 基准 | 股票池等权（信号股 vs 池内平均） |
| 入场价 | 信号次日开盘价 |

## 3. 数据源验证结果（已实测通过）

- 成分：`ak.index_stock_cons_csindex(symbol="000300")` → 300 只，含代码/名称/交易所。
- 个股日线：**腾讯源** `ak.stock_zh_a_hist_tx(symbol, start_date, end_date, adjust="qfq")`，3 年约 727 根。返回 open/close/high/low/amount（amount 实为成交量手）。
  - 东财源 `stock_zh_a_hist` 实测对本机 IP 限流（300 只仅 16 只成功，283 只 `RemoteDisconnected`），且代理池为空无法换代理，故弃用。
  - 腾讯源缺成交额（元）/换手率/振幅/涨跌幅，但**与实盘 run_close.bat 的数据源一致**（实盘也用腾讯源），反而消除数据源差异偏差。
- 指数日线：`ak.stock_zh_index_daily_tx(symbol="sh000300")`，5262 根，2005 至今。用于等权基准与 RS 分位的基准涨幅。

## 4. 方法学

### 4.1 逐日重放（核心）

对回测区间内每一个交易日 t（自预热完成日起）：

1. 对池内每只股票取"截至 t 的历史切片"（前复权 qfq），调用**与实盘完全相同的判定函数**得出该日的信号。
   - 复用（不重写），保证回测逻辑 = 实盘逻辑：
     - 动量：`screen_momentum.trend_template / vcp_contraction / pivot_info / extension_info / grade`（[scripts/ashare/screen_momentum.py](scripts/ashare/screen_momentum.py)）
     - Stockbee：`momentum_burst.evaluate_burst`（[skills/ashare-stockbee-signals/scripts/momentum_burst.py](skills/ashare-stockbee-signals/scripts/momentum_burst.py)）
     - VCP：`vcp_math.trend_template / recent_contractions / is_shrinking / volume_dryup / pivot_price / score_vcp`（[skills/ashare-vcp/scripts/vcp_math.py](skills/ashare-vcp/scripts/vcp_math.py)）
2. 当日命中的（source × 股票）记为一条**信号事件**，附评级/评分。
3. 同一股票不同日重复命中，各算一条事件（见 §5.4 自相关说明）。

### 4.2 历史快照的重建（关键约束）

三个筛选器的"粗筛"都依赖当日快照（price / float_mv / turnover_rate / name 含 ST）。历史没有快照，腾讯源日线缺换手率/成交额字段，故**粗筛放宽**为：

- `price` = 当日收盘价，限定 3–300 元
- `非 ST` = 用成分接口的"成分券名称"判断（历史名称变化忽略）
- 有成交量（volume_lots > 0）

不再做流通市值 ≥20 亿、换手率 ≥0.5% 过滤（腾讯源无字段可重建；沪深300 池本身隐含流动性筛选）。此放宽已在 §5 偏差中注明。

### 4.3 RS 分位

VCP 趋势模板需要 `rs_percentile`。按实盘口径：个股 120 日涨幅相对沪深300指数同期涨幅，在**当日池内横截面**算百分位，≥70 才算强。

### 4.4 入场与 forward 收益

- 入场：信号日次日开盘价（A 股 T+1 可成交的悲观假设）。
- 收益：持有至 T+1 / T+5 / T+10 / T+20 收盘价（按交易日顺延，停牌日跳过）。
- 成本：往返约 0.11%（佣金 0.025% 买 + 印花税 0.05% 卖 + 过户费 0.001%×2），作为**摩擦敏感性**单列（主结论给含/不含摩擦两列）。

### 4.5 基准（股票池等权）

同一交易日，池内所有"有足够历史且可交易"的股票，次日开盘价买入、同 horizon 收盘卖出的**等权平均收益**。信号组超额 = 信号组收益 − 等权池收益。

### 4.6 统计

每个 信号源 × horizon，输出：

- 样本数（backtest-expert：≥30 为下限，100+ 为佳）
- 平均收益、中位收益、胜率（>0 比例）
- 平均超额、超额中位、超胜率（跑赢基准比例）
- t 检验 / p 值（重叠窗口，标注非独立）
- 按评级 A/B/C 分层、按年份分层（时间稳健性）

**说明**：这是开放式 forward 收益统计（不建模持仓退出/账户曲线），`evaluate_backtest` 的 8 维评分（含 max_drawdown）不适用，不做端到端评分。

## 5. 已知偏差与限制（如实标注，不回避）

1. **幸存者偏差**：用"今日沪深300成分"回看 3 年，漏掉 3 年内被调出/退市的股票，**结果偏乐观**。报告显著位置标注。
2. **历史名称/市值**：用今日名称与反推市值近似，存在轻微误差。
3. **涨停买不进**：次日开盘一字涨停（主板 10% / 创业板·科创 20%）实际无法买入。记录其占比，单独说明（不静默剔除，避免幸存者二次偏差）。
4. **样本自相关**：同一股票可能连续多日入选，事件非独立；显著性结论按"上界"解读。
5. **数据源差异**：实盘 Stockbee 与回测**同用腾讯源**（成交额缺失，`big_turnover` 触发均不触发），已消除该偏差；但实盘 live 走腾讯源、回测历史用腾讯源的字段完整性一致。
6. **单一区间**：近 3 年主要覆盖一轮行情，未做跨牛熊样本外检验。

## 6. 输出

- 中文报告 `reports/ashare_signal_backtest_YYYYMMDD.{md,json}`（用户偏好中文，覆盖仓库英文约定）。
- 信号事件明细 CSV：`data/ashare/backtest/signal_events_*.csv`（可复核）。
- 结论：每个信号源是否有 edge（超额 > 0 且统计显著）、分级/分年是否稳健。

## 7. 实现任务分解

新建目录 `scripts/ashare/backtest/`（与生产链路隔离，不影响 run_close.bat）：

- **Task 1** `fetch.py`：拉成分 + 腾讯源日线 + 指数日线，缓存到 `data/ashare/backtest/hs300/`；粗筛放宽为"价格/非ST/有量"（腾讯源缺换手率/成交额）。带代理池/熔断（复用 `proxy_pool`），支持断点续跑。
- **Task 2** `replay.py`：逐日重放，复用三源判定函数，产出信号事件 DataFrame（code, source, signal_date, grade, score, ...）。核心：`import` 现成函数，按日切片调用。
- **Task 3** `stats.py`：forward 收益 + 等权基准 + 超额 + 显著性 + 分层。
- **Task 4** `report.py`：中文 md/json 报告 + 明细 CSV。
- **Task 5** `run.py`：主入口编排（`python3 scripts/ashare/backtest/run.py --years 3 --output-dir reports/`），默认全流程，可用 `--skip-fetch` 复用缓存。
- **测试** `tests/test_backtest_*.py`：fixture（构造已知走势的小样本）验证重放与收益计算的正确性（含一个已知答案的 golden case）。

## 8. 预估

- 联网拉数据：300 只 × 0.3s 暂停 ≈ 几分钟（有失败重试）。
- 重放：约 600 交易日 × 300 只 × 3 源轻量判定，预计几分钟到十几分钟。
- 输出：报告 + 明细 + 结论。
