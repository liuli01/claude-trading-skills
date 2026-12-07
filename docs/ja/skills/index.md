---
layout: default
title: スキルガイド
parent: 日本語
nav_order: 3
has_children: true
lang_peer: /en/skills/
permalink: /ja/skills/
---

# スキルガイド

各スキルの実践ガイドです。具体的な使用例、ワークフローの解説、活用のコツを含みます。

手動作成ガイド（★マーク）は10セクション構成の詳細ガイドです。自動生成ガイドはSKILL.mdから概要・前提条件・ワークフロー・リソース一覧を抽出したものです。

> 検索は英語スキル名（"CANSLIM", "VCP", "FinViz"等）での検索を推奨します。日本語の部分一致検索は制限があります。
{: .note }

---

## 利用可能なガイド

| スキル | 概要 | API |
|--------|------|-----|
| [Ashare Breadth]({{ '/ja/skills/ashare-breadth/' | relative_url }}) | A股市场宽度看板：MA20/MA50/MA200 上方占比、涨跌家数、52 周新高新低，合成 0-100 宽度分（STRONG/NEUTRAL/WEAK/PANIC），并与市场闸门交叉检查。Use when the user... | <span class="badge badge-free">API不要</span> |
| [Ashare Breakout Planner]({{ '/ja/skills/ashare-breakout-planner/' | relative_url }}) | A股突破交易计划：读取 VCP 报告，生成买点、止损、2R/3R 目标、整手股数与仓位上限（含 T+1 与闸门限仓）。Use when the user asks about 突破买入计划、VCP 买点、止损位、仓位计算 | <span class="badge badge-free">API不要</span> |
| [Ashare CANSLIM Lite]({{ '/ja/skills/ashare-canslim-lite/' | relative_url }}) | A股 CANSLIM-lite 选股：akshare 业绩报表做 C（当季盈利）/A（年度盈利）/N（距52周高）/S（换手）/L（相对强度）五维评分，M 维度直接对接市场闸门并强制降档；I（机构）无免费数据不计分。Use when... | <span class="badge badge-free">API不要</span> |
| [Ashare Contrarian Gate]({{ '/ja/skills/ashare-contrarian-gate/' | relative_url }}) | A股逆向闸门：消费「利好不涨」报告，用事件后价格行为（跌破MA20且MA20下行/事件后新高）合成 READY/WATCH/REJECT 逆向布局状态。Use when the user asks about... | <span class="badge badge-free">API不要</span> |
| [Ashare Dividend Growth Pullback]({{ '/ja/skills/ashare-dividend-growth-pullback/' | relative_url }}) | A股红利成长回调筛选：分红 2 年 CAGR ≥10%、股息率 ≥1 | <span class="badge badge-free">API不要</span> |
| [Ashare Dividend Screener]({{ '/ja/skills/ashare-dividend-screener/' | relative_url }}) | A股分红筛选器：akshare 分红明细聚合年度每股分红，筛选连续多年分红（默认≥3年）且股息率达标（默认≥2%）的标的，A/B/C 分级并附带市场闸门状态。Use when the user asks about... | <span class="badge badge-free">API不要</span> |
| [Ashare Downtrend Duration]({{ '/ja/skills/ashare-downtrend-duration/' | relative_url }}) | A股下跌时长分析：滚动窗口峰谷检测识别回调段（深度≥5%、持续≥3交易日），统计时长分布并按市值分层，输出 HTML 直方图。Use when the user asks about A股回调时长、下跌持续多久、峰谷分析、调整周期统计 | <span class="badge badge-free">API不要</span> |
| [Ashare Earnings Calendar]({{ '/ja/skills/ashare-earnings-calendar/' | relative_url }}) | A股财报日历：巨潮披露日历给出逐只预约/变更/实际披露日期，按窗口列出披露日程；一季报/三季报按法定截止日提示。Use when the user asks about A股财报日历、什么时候出业绩、预约披露日期 | <span class="badge badge-free">API不要</span> |
| [Ashare Earnings Reaction]({{ '/ja/skills/ashare-earnings-reaction/' | relative_url }}) | A股财报后反应分析：用业绩报表公告日定位事件，按跳空 25%、财报前趋势 30%、量能放大 20%、MA200 15%、MA50 10% 五因子评分，A/B/C/D 分级。Use when the user asks about... | <span class="badge badge-free">API不要</span> |
| [Ashare Economic Calendar]({{ '/ja/skills/ashare-economic-calendar/' | relative_url }}) | A股宏观日历：按惯例排期生成 PMI、CPI/PPI、进出口、金融数据、经济数据、LPR、GDP 的未来发布时间（遇周末顺延），可选附带最新已公布值。Use when the user asks about... | <span class="badge badge-free">API不要</span> |
| [Ashare Episodic Pivot]({{ '/ja/skills/ashare-episodic-pivot/' | relative_url }}) | A股事件驱动突破（Episodic Pivot）：扫描近几个交易日的跳空≥3%、涨幅≥4%、量比≥2 | <span class="badge badge-free">API不要</span> |
| [Ashare ETF Rotation]({{ '/ja/skills/ashare-etf-rotation/' | relative_url }}) | A股 ETF 轮动排名：23 只宽基/行业/风格/债券/黄金/跨境 ETF 的 20/60/120 日收益、60 日超额、MA 趋势与回撤，输出 LEADING/EMERGING/FADING/WEAK 与攻防轮动... | <span class="badge badge-free">API不要</span> |
| [Ashare Futures Crowding]({{ '/ja/skills/ashare-futures-crowding/' | relative_url }}) | A股股指期货拥挤度（COT替代）：IF/IC/IH/IM 持仓量250日分位 + 基差 + QVIX分位，输出 EXTREME_FEAR/CROWDED_SHORT/CROWDED_LONG/NEUTRAL 指数级逆向信号。Use... | <span class="badge badge-free">API不要</span> |
| [Ashare Global Signal]({{ '/ja/skills/ashare-global-signal/' | relative_url }}) | A股盘前外盘信号：美股隔夜（道指/标普/纳指）+ 日韩台早盘（日经225/首尔综合/台湾加权）涨跌与合成情绪 RISK_ON/SOFT_OFF/RISK_OFF/PANIC/SELL_BIAS/CAUTIOUS/NEUTRAL，作为... | <span class="badge badge-free">API不要</span> |
| [Ashare Institutional Flow]({{ '/ja/skills/ashare-institutional-flow/' | relative_url }}) | A股机构流向：近N天龙虎榜机构净买额占比 + 最新季度机构持股比例变化 + 股东户数变化，加权评分 STRONG/NEUTRAL/WEAK，识别机构吸筹标的。Use when the user asks about... | <span class="badge badge-free">API不要</span> |
| [Ashare Kanchi Dividend Review Monitor]({{ '/ja/skills/ashare-kanchi-dividend-review-monitor/' | relative_url }}) | A股 Kanchi 红利复盘监控：对持仓或 SOP 候选执行 T1 砍息/T2 股息率过低/T3 质量恶化/T4 破位/T5 披露缺失 五项触发检查，输出 OK/WARN/REVIEW 队列。Use when the user... | <span class="badge badge-free">API不要</span> |
| [Ashare Kanchi Dividend SOP]({{ '/ja/skills/ashare-kanchi-dividend-sop/' | relative_url }}) | A股 Kanchi 红利 SOP：五步评分（股息率门槛/连续分红/质量/估值/回调买点），输出 PASS/WAIT_ENTRY/REVIEW/REJECT 档位与买点价，可直接消费分红筛选器输出。Use when the user... | <span class="badge badge-free">API不要</span> |
| [Ashare Macro Regime]({{ '/ja/skills/ashare-macro-regime/' | relative_url }}) | A股宏观 Regime 检测：六因子投票（沪深300趋势、大小盘、成长价值、10Y国债利率、期限利差、量能），输出 RISK_ON/NEUTRAL/RISK_OFF 与风格建议。Use when the user asks... | <span class="badge badge-free">API不要</span> |
| [Ashare Market Gate]({{ '/ja/skills/ashare-market-gate/' | relative_url }}) | A股市场总闸门：IBD 派发日监控 + 欧奈尔 FTD 跟进日检测，回答"现在能不能做"。跟踪上证指数/创业板指/科创50，输出 NORMAL/CAUTION/HIGH/SEVERE 闸门等级与新仓上限建议。Use when the... | <span class="badge badge-free">API不要</span> |
| [Ashare Market Top Detector]({{ '/ja/skills/ashare-market-top-detector/' | relative_url }}) | A股市场顶部风险检测：合成闸门 level、市场宽度、风格轮动与有效派发日数，输出 LOW/MEDIUM/HIGH/EXTREME 顶部风险与仓位建议。Use when the user asks about... | <span class="badge badge-free">API不要</span> |
| [Ashare Mover Study]({{ '/ja/skills/ashare-mover-study/' | relative_url }}) | A股涨停研究：按板别（主板10%/创业板科创板20%/北交所30%）识别近 120 个交易日的涨停事件，统计次日跳空、次日收益、5 日最大与收盘涨幅，并按市值分层对比。Use when the user asks about... | <span class="badge badge-free">API不要</span> |
| [Ashare News Reaction Failure]({{ '/ja/skills/ashare-news-reaction-failure/' | relative_url }}) | A股「利好不涨」检测：以业绩公告（净利同比≥门槛）为事件，用事件前 60 日涨幅作拥挤度代理，识别公告后跑输基准的利好不涨信号并评分 A/B/C。Use when the user asks about 利好不涨、逆向信号、news... | <span class="badge badge-free">API不要</span> |
| [Ashare Options Assistant]({{ '/ja/skills/ashare-options-assistant/' | relative_url }}) | A股 ETF 期权助手（简化版）：QVIX 隐含波动率分位/regime + 50ETF 期权链 ATM 跨式成本与盈亏平衡（按 put-call parity 识别 ATM，不依赖标的现价）。Use when the user... | <span class="badge badge-free">API不要</span> |
| [Ashare Pair Trade]({{ '/ja/skills/ashare-pair-trade/' | relative_url }}) | A股配对交易筛选：本地日线两两检验对数价格相关性（默认≥0 | <span class="badge badge-free">API不要</span> |
| [Ashare PEAD Lite]({{ '/ja/skills/ashare-pead-lite/' | relative_url }}) | A股 PEAD-lite 筛选：用业绩报表公告日定位事件，过滤正向反应日（1%-13%），跟踪 MONITORING/PULLBACK/BREAKOUT/EXPIRED 阶段并按盈利惊喜、反应强度、漂移质量与结构评分。Use... | <span class="badge badge-free">API不要</span> |
| [Ashare Position Sizer]({{ '/ja/skills/ashare-position-sizer/' | relative_url }}) | A股仓位计算器：按风险预算算整手股数、仓位上限截断、涨跌停价与交易成本（佣金/印花税/过户费）。Use when the user asks about A股仓位、买多少股、止损仓位、涨跌停价、交易成本 | <span class="badge badge-free">API不要</span> |
| [Ashare Stockbee Signals]({{ '/ja/skills/ashare-stockbee-signals/' | relative_url }}) | A股 Stockbee 信号筛选：动量爆发（4%突破/实体突破/区间扩张）+ 衰竭锤子（下穿回收+长下影反转），闸门感知。Use when the user asks about... | <span class="badge badge-free">API不要</span> |
| [Ashare Theme Detector]({{ '/ja/skills/ashare-theme-detector/' | relative_url }}) | A股主题检测器：用自维护主题成分表 + 本地日线计算各主题 20/60 日收益中位数与 MA50 宽度，跨主题 z 分排名并输出 LEADING/EMERGING/FADING/WEAK 信号与领涨股。Use when the... | <span class="badge badge-free">API不要</span> |
| [Ashare VCP]({{ '/ja/skills/ashare-vcp/' | relative_url }}) | A股 VCP 筛选：Minervini 趋势模板（价格>MA50>MA150>MA200、MA200上行、距52周高≤25%、RS≥70）+ 波动收缩形态（回撤逐次收窄、量能枯竭），输出买点与分级。Use when the user... | <span class="badge badge-free">API不要</span> |
| [Backtest Expert]({{ '/ja/skills/backtest-expert/' | relative_url }}) ★ | Expert guidance for systematic backtesting of trading strategies | <span class="badge badge-free">API不要</span> |
| [Breadth Chart Analyst]({{ '/ja/skills/breadth-chart-analyst/' | relative_url }}) | This skill should be used when analyzing market breadth charts, specifically the S&P 500 Breadth Index (200-Day MA... | <span class="badge badge-free">API不要</span> |
| [Breakout Trade Planner]({{ '/ja/skills/breakout-trade-planner/' | relative_url }}) | Generate Minervini-style breakout trade plans from VCP screener output with worst-case risk calculation, portfolio... | <span class="badge badge-free">API不要</span> |
| [CANSLIM Screener]({{ '/ja/skills/canslim-screener/' | relative_url }}) ★ | Screen US stocks using William O'Neil's CANSLIM growth stock methodology | <span class="badge badge-api">FMP必須</span> |
| [Contrarian Setup Gate]({{ '/ja/skills/contrarian-setup-gate/' | relative_url }}) | Synthesize the three Jason Shapiro contrarian-pipeline verdicts (COT crowding, news-reaction failure, weekly... | <span class="badge badge-free">API不要</span> |
| [COT Contrarian Detector]({{ '/ja/skills/cot-contrarian-detector/' | relative_url }}) | Detect crowded speculative positioning in CFTC futures markets (COT report analysis) to find contrarian setups using... | <span class="badge badge-api">FMP必須</span> |
| [Crypto Regime Analyzer]({{ '/ja/skills/crypto-regime-analyzer/' | relative_url }}) | Quantifies crypto market regime health using free, keyless public data (CoinGecko + Binance funding) | <span class="badge badge-free">API不要</span> |
| [Data Quality Checker]({{ '/ja/skills/data-quality-checker/' | relative_url }}) | Validate data quality in market analysis documents and blog articles before publication | <span class="badge badge-free">API不要</span> |
| [Dividend Growth Pullback Screener]({{ '/ja/skills/dividend-growth-pullback-screener/' | relative_url }}) | Use this skill to find high-quality dividend growth stocks (12%+ annual dividend growth, 1 | <span class="badge badge-api">FMP必須</span> <span class="badge badge-optional">FINVIZ任意</span> |
| [Downtrend Duration Analyzer]({{ '/ja/skills/downtrend-duration-analyzer/' | relative_url }}) | Analyze historical downtrend durations and generate interactive HTML histograms showing typical correction lengths... | <span class="badge badge-api">FMP必須</span> |
| [Drawdown Circuit Breaker]({{ '/ja/skills/drawdown-circuit-breaker/' | relative_url }}) | Evaluate account-level drawdown circuit breaker rules from trader-memory-core state and decide whether new trade... | <span class="badge badge-free">API不要</span> |
| [Dual Axis Skill Reviewer]({{ '/ja/skills/dual-axis-skill-reviewer/' | relative_url }}) | Review skills in any project using a dual-axis method: (1) deterministic code-based checks (structure, scripts,... | <span class="badge badge-free">API不要</span> |
| [Earnings Calendar]({{ '/ja/skills/earnings-calendar/' | relative_url }}) | This skill retrieves upcoming earnings announcements for US stocks using the Financial Modeling Prep (FMP) API | <span class="badge badge-api">FMP必須</span> |
| [Earnings Trade Analyzer]({{ '/ja/skills/earnings-trade-analyzer/' | relative_url }}) | Analyze recent post-earnings stocks using a 5-factor scoring system (Gap Size, Pre-Earnings Trend, Volume Trend,... | <span class="badge badge-api">FMP必須</span> |
| [Economic Calendar Fetcher]({{ '/ja/skills/economic-calendar-fetcher/' | relative_url }}) | Fetch upcoming economic events and data releases using FMP API | <span class="badge badge-api">FMP必須</span> |
| [Edge Candidate Agent]({{ '/ja/skills/edge-candidate-agent/' | relative_url }}) | Generate and prioritize US equity long-side edge research tickets from EOD observations, then export pipeline-ready... | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> |
| [Edge Concept Synthesizer]({{ '/ja/skills/edge-concept-synthesizer/' | relative_url }}) | Abstract detector tickets and hints into reusable edge concepts with thesis, invalidation signals, and strategy... | <span class="badge badge-free">API不要</span> |
| [Edge Hint Extractor]({{ '/ja/skills/edge-hint-extractor/' | relative_url }}) | Extract edge hints from daily market observations and news reactions, with optional LLM ideation, and output... | <span class="badge badge-free">API不要</span> |
| [Edge Pipeline Orchestrator]({{ '/ja/skills/edge-pipeline-orchestrator/' | relative_url }}) | Orchestrate the full edge research pipeline from candidate detection through strategy design, review, revision, and... | <span class="badge badge-free">API不要</span> |
| [Edge Signal Aggregator]({{ '/ja/skills/edge-signal-aggregator/' | relative_url }}) | Aggregate and rank signals from multiple edge-finding skills (edge-candidate-agent, theme-detector, sector-analyst,... | <span class="badge badge-free">API不要</span> |
| [Edge Strategy Designer]({{ '/ja/skills/edge-strategy-designer/' | relative_url }}) | Convert abstract edge concepts into strategy draft variants and optional exportable ticket YAMLs for... | <span class="badge badge-free">API不要</span> |
| [Edge Strategy Reviewer]({{ '/ja/skills/edge-strategy-reviewer/' | relative_url }}) | Critically review strategy drafts from edge-strategy-designer for edge plausibility, overfitting risk, sample size... | <span class="badge badge-free">API不要</span> |
| [Exit Manager]({{ '/ja/skills/exit-manager/' | relative_url }}) | Evaluate exit rules for saved long positions without placing broker orders | <span class="badge badge-free">API不要</span> |
| [Exposure Coach]({{ '/ja/skills/exposure-coach/' | relative_url }}) | Generate a one-page Market Posture summary with net exposure ceiling, growth-vs-value bias, participation breadth,... | <span class="badge badge-free">API不要</span> |
| [Finviz Screener]({{ '/ja/skills/finviz-screener/' | relative_url }}) ★ | Build and open FinViz screener URLs from natural language requests | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FINVIZ任意</span> |
| [FTD Detector]({{ '/ja/skills/ftd-detector/' | relative_url }}) | Detects Follow-Through Day (FTD) signals for market bottom confirmation using William O'Neil's methodology | <span class="badge badge-api">FMP必須</span> |
| [Futures Position Sizer]({{ '/ja/skills/futures-position-sizer/' | relative_url }}) | Calculate contract-based futures position sizes from a direction, entry, and stop-loss, using verified per-symbol... | <span class="badge badge-free">API不要</span> |
| [Fxmacrodata Calendar]({{ '/ja/skills/fxmacrodata-calendar/' | relative_url }}) | Fetch official FXMacroData macro release-calendar events for trade planning, macro regime checks, and event-risk filters | <span class="badge badge-free">API不要</span> |
| [Ibd Distribution Day Monitor]({{ '/ja/skills/ibd-distribution-day-monitor/' | relative_url }}) | Detect IBD-style Distribution Days for QQQ/SPY (close down at least 0 | <span class="badge badge-api">FMP必須</span> |
| [Institutional Flow Tracker]({{ '/ja/skills/institutional-flow-tracker/' | relative_url }}) | Use this skill to track institutional investor ownership changes and portfolio flows using 13F filings data | <span class="badge badge-api">FMP必須</span> |
| [Kanchi Dividend Review Monitor]({{ '/ja/skills/kanchi-dividend-review-monitor/' | relative_url }}) | Monitor dividend portfolios with Kanchi-style forced-review triggers (T1-T5) and convert anomalies into... | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> |
| [Kanchi Dividend SOP]({{ '/ja/skills/kanchi-dividend-sop/' | relative_url }}) | Convert Kanchi-style dividend investing into a repeatable US-stock operating procedure | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> |
| [Kanchi Dividend US Tax Accounting]({{ '/ja/skills/kanchi-dividend-us-tax-accounting/' | relative_url }}) | Provide US dividend tax and account-location workflow for Kanchi-style income portfolios | <span class="badge badge-free">API不要</span> |
| [Macro Regime Detector]({{ '/ja/skills/macro-regime-detector/' | relative_url }}) | Detect structural macro regime transitions (1-2 year horizon) using cross-asset ratio analysis | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> |
| [Manifoldbt Backtester]({{ '/ja/skills/manifoldbt-backtester/' | relative_url }}) | Runs a declarative strategy spec over OHLCV bars with the manifoldbt Rust engine, pairs the fill log into round... | <span class="badge badge-free">API不要</span> |
| [Market Breadth Analyzer]({{ '/ja/skills/market-breadth-analyzer/' | relative_url }}) ★ | Quantifies market breadth health using TraderMonty's public CSV data | <span class="badge badge-free">API不要</span> |
| [Market Environment Analysis]({{ '/ja/skills/market-environment-analysis/' | relative_url }}) | Comprehensive market environment analysis and reporting tool | <span class="badge badge-free">API不要</span> |
| [Market News Analyst]({{ '/ja/skills/market-news-analyst/' | relative_url }}) ★ | This skill should be used when analyzing recent market-moving news events and their impact on equity markets and... | <span class="badge badge-free">API不要</span> |
| [Market Top Detector]({{ '/ja/skills/market-top-detector/' | relative_url }}) | Assesses heuristic market top risk using O'Neil Distribution Days, Minervini Leading Stock Deterioration, and Monty... | <span class="badge badge-api">FMP必須</span> |
| [Mt5 Robot Tester]({{ '/ja/skills/mt5-robot-tester/' | relative_url }}) | Select the best MetaTrader 5 trading robots (Expert Advisors) that have not been backtested yet, by running the MT5... | <span class="badge badge-free">API不要</span> |
| [News Reaction Failure Analyzer]({{ '/ja/skills/news-reaction-failure-analyzer/' | relative_url }}) | Judge whether a market FAILED to react to news favorable to a crowded speculative position — step 2 of Jason... | <span class="badge badge-api">FMP必須</span> |
| [Options Strategy Advisor]({{ '/ja/skills/options-strategy-advisor/' | relative_url }}) | Options trading strategy analysis and simulation tool | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> |
| [Pair Trade Screener]({{ '/ja/skills/pair-trade-screener/' | relative_url }}) | Statistical arbitrage tool for identifying and analyzing pair trading opportunities | <span class="badge badge-api">FMP必須</span> |
| [Parabolic Short Trade Planner]({{ '/ja/skills/parabolic-short-trade-planner/' | relative_url }}) | Screen US equities for parabolic exhaustion patterns and generate conditional pre-market short plans, then evaluate... | <span class="badge badge-api">FMP必須</span> <span class="badge badge-optional">Alpaca任意</span> |
| [PEAD Screener]({{ '/ja/skills/pead-screener/' | relative_url }}) | Screen post-earnings gap-up stocks for PEAD (Post-Earnings Announcement Drift) patterns | <span class="badge badge-api">FMP必須</span> |
| [Portfolio Manager]({{ '/ja/skills/portfolio-manager/' | relative_url }}) | Comprehensive portfolio analysis using Alpaca MCP Server integration to fetch holdings and positions, then analyze... | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">Alpaca任意</span> |
| [Position Sizer]({{ '/ja/skills/position-sizer/' | relative_url }}) ★ | Calculate risk-based position sizes for long stock trades | <span class="badge badge-free">API不要</span> |
| [Pre Trade Discipline Gate]({{ '/ja/skills/pre-trade-discipline-gate/' | relative_url }}) | Evaluate a local pre-trade checklist before manual order entry, blocking planless, oversized, revenge-risk,... | <span class="badge badge-free">API不要</span> |
| [Residual Edge Analyzer]({{ '/ja/skills/residual-edge-analyzer/' | relative_url }}) | Separate a strategy return series into declared baseline exposure and residual edge with returns-based OLS... | <span class="badge badge-free">API不要</span> |
| [Scenario Analyzer]({{ '/ja/skills/scenario-analyzer/' | relative_url }}) | Skill that analyzes 18-month scenarios from a news headline | <span class="badge badge-free">API不要</span> |
| [Sector Analyst]({{ '/ja/skills/sector-analyst/' | relative_url }}) | This skill should be used when analyzing sector rotation patterns and market cycle positioning | <span class="badge badge-free">API不要</span> |
| [Signal Postmortem]({{ '/ja/skills/signal-postmortem/' | relative_url }}) | Record and analyze post-trade outcomes for signals generated by edge pipeline and other skills | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> |
| [Skill Designer]({{ '/ja/skills/skill-designer/' | relative_url }}) | Design new Claude skills from structured idea specifications | <span class="badge badge-free">API不要</span> |
| [Skill Idea Miner]({{ '/ja/skills/skill-idea-miner/' | relative_url }}) | Mine Claude Code session logs for skill idea candidates | <span class="badge badge-free">API不要</span> |
| [Skill Integration Tester]({{ '/ja/skills/skill-integration-tester/' | relative_url }}) | Validate multi-skill workflows defined in CLAUDE | <span class="badge badge-free">API不要</span> |
| [Stanley Druckenmiller Investment]({{ '/ja/skills/stanley-druckenmiller-investment/' | relative_url }}) | Druckenmiller Strategy Synthesizer - Integrates 8 upstream skill outputs (Market Breadth, Uptrend Analysis, Market... | <span class="badge badge-free">API不要</span> |
| [Stockbee 20pct Study]({{ '/ja/skills/stockbee-20pct-study/' | relative_url }}) | Build and maintain a Stockbee-style daily 20% mover study for US equities by scanning +20%/-20% movers, classifying... | <span class="badge badge-api">FMP必須</span> |
| [Stockbee Episodic Pivot Analyzer]({{ '/ja/skills/stockbee-episodic-pivot-analyzer/' | relative_url }}) | Analyze Stockbee-style Day 1 Episodic Pivot candidates from earnings, guidance raises, M&A, FDA/regulatory... | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> |
| [Stockbee Exhaustion Hammer Screener]({{ '/ja/skills/stockbee-exhaustion-hammer-screener/' | relative_url }}) | Screen US stocks for Stockbee-style selling-exhaustion hammer setups using prior momentum, pullback depth,... | <span class="badge badge-api">FMP必須</span> |
| [Stockbee Momentum Burst Screener]({{ '/ja/skills/stockbee-momentum-burst-screener/' | relative_url }}) | Screen US stocks for Stockbee-style short-term Momentum Burst setups using 4% breakout, dollar breakout, range... | <span class="badge badge-api">FMP必須</span> |
| [Stockbee Setup Fluency Trainer]({{ '/ja/skills/stockbee-setup-fluency-trainer/' | relative_url }}) | Build a Stockbee-style setup model book from momentum-burst screener candidates, then update 3-day and 5-day forward... | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> |
| [Strategy Pivot Designer]({{ '/ja/skills/strategy-pivot-designer/' | relative_url }}) | Detect backtest iteration stagnation and generate structurally different strategy pivot proposals when parameter... | <span class="badge badge-free">API不要</span> |
| [Technical Analyst]({{ '/ja/skills/technical-analyst/' | relative_url }}) | This skill should be used when analyzing weekly price charts for stocks, stock indices, cryptocurrencies, or forex pairs | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> |
| [Theme Detector]({{ '/ja/skills/theme-detector/' | relative_url }}) ★ | Detect and analyze trending market themes across sectors | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> <span class="badge badge-optional">FINVIZ任意</span> |
| [Trade Hypothesis Ideator]({{ '/ja/skills/trade-hypothesis-ideator/' | relative_url }}) | Rank trading hypotheses from evidence, design a strategy from a goal, or check a research blueprint | <span class="badge badge-free">API不要</span> |
| [Trade Performance Coach]({{ '/ja/skills/trade-performance-coach/' | relative_url }}) | Review closed trades, partial exits, and monthly trade aggregates for process adherence, risk discipline, execution... | <span class="badge badge-free">API不要</span> |
| [Trader Memory Core]({{ '/ja/skills/trader-memory-core/' | relative_url }}) | Track investment theses across their lifecycle — from screening idea to closed position with postmortem | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> |
| [Trading Skills Navigator]({{ '/ja/skills/trading-skills-navigator/' | relative_url }}) | Recommend the right trading workflow, skillset, API profile, and setup path from a natural-language goal | <span class="badge badge-free">API不要</span> |
| [Uptrend Analyzer]({{ '/ja/skills/uptrend-analyzer/' | relative_url }}) | Analyzes market breadth using Monty's Uptrend Ratio Dashboard data to diagnose the current market environment | <span class="badge badge-free">API不要</span> |
| [US Market Bubble Detector]({{ '/ja/skills/us-market-bubble-detector/' | relative_url }}) ★ | Evaluates market bubble risk through quantitative data-driven analysis using the revised Minsky/Kindleberger... | <span class="badge badge-free">API不要</span> |
| [US Stock Analysis]({{ '/ja/skills/us-stock-analysis/' | relative_url }}) ★ | Comprehensive US stock analysis including fundamental analysis (financial metrics, business quality, valuation),... | <span class="badge badge-free">API不要</span> |
| [US Undervalued Growth Screener]({{ '/ja/skills/us-undervalued-growth-screener/' | relative_url }}) | Autonomously screen NYSE, Nasdaq, and NYSE American operating-company stocks for undervalued-growth/GARP... | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FMP任意</span> |
| [Value Dividend Screener]({{ '/ja/skills/value-dividend-screener/' | relative_url }}) | Screen US stocks for high-quality dividend opportunities combining value characteristics (P/E ratio under 20, P/B... | <span class="badge badge-api">FMP必須</span> <span class="badge badge-optional">FINVIZ任意</span> |
| [VCP Intraday Entry]({{ '/ja/skills/vcp-intraday-entry/' | relative_url }}) | Check a frozen daily VCP trade plan against completed US regular-session 5-minute bars and same-slot relative volume | <span class="badge badge-free">API不要</span> |
| [VCP Screener]({{ '/ja/skills/vcp-screener/' | relative_url }}) ★ | Screen S&P 500 or all US-listed stocks for Mark Minervini's Volatility Contraction Pattern (VCP), with a broader... | <span class="badge badge-api">FMP必須</span> |
| [Volatility Target Sizer]({{ '/ja/skills/volatility-target-sizer/' | relative_url }}) | Compute a volatility-targeted holding weight and the trade quantity needed to reach it, from a user-supplied price CSV | <span class="badge badge-free">API不要</span> |
| [Weekly Performance Digest]({{ '/ja/skills/weekly-performance-digest/' | relative_url }}) | Generate a weekly performance summary from closed trader-memory-core theses — win rate, expectancy, profit factor,... | <span class="badge badge-free">API不要</span> |

★ = 使用例・トラブルシューティング・CLIリファレンスを含む詳細ガイド

全スキルの一覧は[スキルカタログ]({{ '/ja/skill-catalog/' | relative_url }})を参照してください。
