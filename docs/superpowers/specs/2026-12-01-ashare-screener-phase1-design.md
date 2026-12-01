# A 股选股筛选器适配 —— 第一阶段设计文档

**日期：** 2026-12-01
**状态：** 已获用户批准
**范围：** 统一数据层 + 动量突破筛选器

## 背景与目标

本仓库（claude-trading-skills，第三方开源项目的本地副本，不回上游）的 14 个选股筛选器全部绑定美股数据源（FMP/FINVIZ），无法用于 A 股。用户需要一套 A 股选股工具。

已确认的方向性决策：

1. **覆盖四种选股风格**：动量突破、基本面成长、配对交易、财报事件
2. **全市场两阶段筛选**：先用东财全市场快照粗筛（一次请求），再对候选股拉历史 K 线精筛
3. **交付形式**：独立脚本（`scripts/ashare/`），不做正式 skill，不背仓库文档规范
4. **分四阶段交付**：① 数据层+动量突破 → ② 基本面成长 → ③ 配对交易 → ④ 财报事件，每阶段独立可用

本设计文档只覆盖第一阶段。

## 架构

```
scripts/ashare/
├── data_layer.py        # 统一数据层：全市场快照、日线缓存、增量更新
└── screen_momentum.py   # 动量突破筛选（VCP 简化版 + 趋势模板）
data/ashare/             # 本地缓存（CSV，已加入 .gitignore）
├── snapshot/            # 每日全市场快照 snapshot_YYYYMMDD.csv
└── bars/                # 每票一个日线 CSV，如 600519.csv
reports/                 # 输出（ashare_momentum_YYYYMMDD.md / .json）
```

两个单元职责清晰、可独立测试：

- `data_layer.py`：只负责数据获取与缓存，不做任何筛选逻辑
- `screen_momentum.py`：只负责筛选逻辑，通过 data_layer 拿数据，不直接碰网络

## 数据层设计

依赖 akshare（用户机器已装 1.18.64）+ pandas（3.0.3）。缓存用 CSV，零新增依赖。

| 函数 | akshare 接口 | 说明 |
|------|-------------|------|
| `get_snapshot(refresh=False)` | `stock_zh_a_spot_em()` | 全市场快照，一次请求约 5400 只；默认读当日缓存 |
| `get_daily_bars(symbol, days=300)` | `stock_zh_a_hist(adjust="qfq")` | 前复权日线；读本地 CSV，只增量拉取缓存最后日期之后的数据 |
| `update_cache(symbols)` | 上述接口 | 批量更新；每次请求间隔 ≥0.3s，失败指数退避重试 3 次（防东财限流） |

约定：

- 快照缓存按自然日去重，同一天重复运行不重复请求
- 日线缓存只保留最近 300 个交易日的窗口（够算 MA250 + 52 周高低）
- 网络错误打到 stderr，退出码遵循仓库规范（0 成功 / 1 错误 / 2 缺依赖）

## 筛选逻辑设计

### Stage 1：粗筛（纯快照，约 10 秒）

从全市场快照过滤：

- 排除：ST/*ST（名称含 "ST"）、停牌（最新价或成交量为空/为 0）、北交所（代码 4/8/920 开头）
- 保留：价格 3–300 元、流通市值 ≥ 20 亿、当日换手率 ≥ 0.5%

预期从约 5400 只筛到几百只进入 Stage 2。

### Stage 2：动量精筛

参考 Minervini 趋势模板 + VCP 波动收缩，按 A 股特点简化：

**趋势模板（Stage 2 简化版）：**

- 收盘价 > MA50 > MA150，且 MA200 向上（今日 MA200 > 20 日前 MA200）
- 现价距 52 周高点 ≤ 25%，且高于 52 周低点 ≥ 30%
- 至少 120 个交易日数据（自动排除次新股）

**波动收缩（VCP 核心）：**

- 5 日振幅 < 10 日振幅 < 20 日振幅（逐级收敛）
- 5 日均量 < 20 日均量（缩量整理）

**突破位：**

- pivot = 近 20 日最高价；现价距 pivot ≤ 5%

**评级：** 全部条件满足 = A；缺 1 项 = B；缺 2 项 = C。趋势模板不通过的直接淘汰，不参与评级。

## 输出

写入 `reports/`：

- `ashare_momentum_YYYYMMDD.md`：可读表格（代码、名称、现价、涨跌幅、收缩比例、pivot、距 pivot 幅度、评级）
- `ashare_momentum_YYYYMMDD.json`：同内容的结构化数据，含各项条件的布尔明细，便于后续流水线消费

报告语言：中文（用户偏好，见记忆 `user-prefers-chinese-reports`）。

## CLI

```bash
# 标准运行（当日缓存优先）
python scripts/ashare/screen_momentum.py --output-dir reports/

# 强制刷新快照
python scripts/ashare/screen_momentum.py --refresh-snapshot

# 调整粗筛参数
python scripts/ashare/screen_momentum.py --min-turnover-rate 1.0 --min-float-mv-yi 30
```

## 错误处理与风控

- akshare 不可用时退出码 2，提示 `pip install akshare`
- 单票历史数据拉取失败：记 warning 跳过，不中断整体运行
- 全市场快照拉取失败：报错退出 1（没有快照无法粗筛）
- 请求间隔 ≥0.3s，指数退避重试，避免触发东财限流

## 测试

`scripts/ashare/tests/`，pytest，**不走网络**：

- 用合成 K 线构造标准收缩形态，验证趋势模板与收缩判定
- 用合成 K 线构造反例（趋势向下 / 波动放大），验证不误报
- 用 fixture 快照 DataFrame 验证粗筛规则（ST 排除、北交所排除、阈值边界）
- 缓存增量更新逻辑：模拟已有 CSV，验证只请求缺失日期

## 预期运行时间

- Stage 1：约 10 秒
- Stage 2：候选约几百只，带缓存约 2–3 分钟

## 后续阶段（不在本设计范围内，仅记录方向）

- 阶段 2：基本面成长（akshare `stock_yjbb_em` 业绩报表：营收/净利同比）
- 阶段 3：配对交易（复用日线缓存，行业内相关性+协整检验）
- 阶段 4：财报事件（业绩预告/披露日期 + 漂移检测，需适配 A 股披露规则）
