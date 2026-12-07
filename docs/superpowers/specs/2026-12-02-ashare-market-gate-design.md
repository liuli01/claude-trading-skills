# A股市场总闸门（ashare-market-gate）设计文档

**日期：** 2026-12-02
**状态：** 已批准（用户选定方案B：完整移植为仓库技能）
**子项目：** 美股技能 A股化移植路线图 2→1→3 的第一阶段（市场总闸门）

## 目标

把 `ibd-distribution-day-monitor`（派发日监控）与 `ftd-detector`（跟进日检测）移植为 A 股仓库技能 `skills/ashare-market-gate/`，回答"现在能不能做"——为本地 A 股动量筛选器与盯盘哨兵提供市场环境总闸门。

## 决策记录（用户已确认）

| 决策点 | 选择 |
|--------|------|
| 架构 | 方案B：完整移植为仓库技能（skills/ashare-market-gate/） |
| 跟踪指数 | 上证指数 sh000001 + 创业板指 sz399006 + 科创50 sh000688 |
| FTD 阈值 | 分指数：上证 1.0% / 创业板 1.5% / 科创50 2.0%（常量可改） |
| 集成 | 状态文件 data/ashare/market_gate.json + screen_momentum 报告头 + watch_positions 闸门变化警报 |

## 数据源

- 指数日线：akshare `stock_zh_index_daily_tx`（腾讯，主源，今日实测可用；东财 `stock_zh_index_daily_em` 拒连时作兜底保留）
- 缓存：`data/ashare/index_bars/<symbol>.csv`，同日复用，`--refresh` 强制刷新
- 评估只基于**已完成交易日**的收盘数据（DD/FTD 均为收盘确认信号）；盘中运行显示"数据截至最近收盘日"
- 量能比较只在同源序列内进行（TX 全量历史单源一致）

## 核心逻辑

### 派发日（DD）——移植自 ibd-distribution-day-monitor

- 判定：收盘跌 ≥0.2%（对前收）且成交量 > 前一日
- 过期：第 25 个交易日后移除
- 提前失效：指数最高价 ≥ DD 收盘 × 1.05
- 窗口计数：d5 / d15 / d25

### 风险分级（每指数）——移植默认阈值

| 等级 | 条件 |
|------|------|
| SEVERE | d25≥6 或 d15≥4；或（收盘<MA50 且 d25≥5） |
| HIGH | d25≥5 或 d15≥3 或 d5≥2 |
| CAUTION | d25≥3 |
| NORMAL | 其他 |

### FTD 状态机——移植自 ftd-detector（简化，保留核心语义）

状态：`NO_SIGNAL / CORRECTION / RALLY_ATTEMPT / FTD_WINDOW / FTD_CONFIRMED / UPTREND_RESUMED / RALLY_FAILED / FTD_INVALIDATED`

- 回调确认：收盘较最近最高收盘回撤 ≥3% 且其间 ≥3 个下跌收盘
- Day 1：回调中首个上涨收盘（或收盘位于当日振幅上半区）
- 反弹失败：盘中最低价 < 参考低点（该回调段最低最低价，Day1 冻结）
- FTD：第 4–10 天，单日涨幅 ≥ 分指数阈值（1.0/1.5/2.0%）且放量（>前一日）
- 第 11 天无 FTD → RALLY_FAILED
- 确认后失效：最低价跌破反弹低点（FTD_INVALIDATED）；自 FTD 后峰值回撤 ≥10% → 重新进入 CORRECTION；创新高 → UPTREND_RESUMED
- 上升趋势承压（lifecycle 简化版）：活跃 DD ≥5 或收盘 < MA50 或收盘 < FTD 日最低

### 三指数合成 → 闸门等级 → 仓位上限

- 任一指数 SEVERE → 总闸门 SEVERE
- 成长指数（创业板/科创50）HIGH → 总闸门 HIGH
- 否则取三指数最高等级
- 映射：NORMAL→100%，CAUTION→60%，HIGH→30%，SEVERE→0%（新仓上限建议）

## 输出

- `reports/ashare_market_gate_YYYYMMDD.md`（中文报告：闸门等级、仓位上限、每指数 DD 计数/活跃DD明细/FTD 状态）
- `reports/ashare_market_gate_YYYYMMDD.json`（完整结构化结果）
- `data/ashare/market_gate.json`（最新状态，供其他工具消费）

## 集成点

1. **screen_momentum.py**：读取 market_gate.json（同日新鲜），报告头部加闸门行；HIGH/SEVERE 时对新买点加降级警告；`--no-gate` 跳过
2. **watch_positions.py**：加载闸门等级，与 watch_state.json 中上次等级比较，变化时输出 ALERT

## 目录结构

```
skills/ashare-market-gate/
├── SKILL.md / requirements.txt / references/methodology.md
└── scripts/
    ├── market_gate.py          # CLI 入口
    ├── models.py               # IndexConfig/DDRecord/IndexResult/GateResult/RiskThresholds
    ├── data_loader.py          # 指数日线（TX主/EM兜底）+ CSV 缓存
    ├── distribution_day_tracker.py
    ├── ftd_tracker.py
    ├── risk_classifier.py
    ├── gate_combiner.py
    ├── report_generator.py
    └── tests/                  # pytest，合成K线 fixture，不依赖网络
```

## 错误处理约定（仓库 cli-error-conventions）

- 错误打印到 stderr；缺依赖 exit 2 并提示 requirements.txt；数据失败 exit 1；网络超时显式设置
- 单指数数据失败 → 该指数标记 `data_error`，不静默丢弃，总闸门降级为"数据不完整"警告

## 测试方案

- 合成 K 线构造：DD 判定/过期/失效边界、风险分级各档、FTD 全状态机路径（含分指数阈值差异）、合成规则、报告生成、CLI 冒烟（--fixture 离线模式）
- 网络层不测；data_loader 的归一化函数用内存 DataFrame 测

## 范围外（YAGNI）

- 不做历史回测选阈值（用户已选定分指数固定阈值）
- 不做盘中实时闸门（DD/FTD 是收盘信号）
- 不移植 market-top-detector 的龙头股恶化/防御轮动分量（留待后续子项目）
- 不做美股版的半日交易量参考日历（A股无半日交易）
