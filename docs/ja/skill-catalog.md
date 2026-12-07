---
layout: default
title: スキル一覧
parent: 日本語
nav_order: 2
lang_peer: /en/skill-catalog/
permalink: /ja/skill-catalog/
---

# スキル一覧
{: .no_toc }

全106個のClaude Trading Skillsをカテゴリ別に紹介します。各スキルのAPI要件バッジで、利用に必要な外部サービスをすぐに確認できます。
{: .fs-6 .fw-300 }

> 検索は英語スキル名（"CANSLIM", "VCP", "FinViz"等）での検索を推奨します。日本語の部分一致検索は制限があります。
{: .note }

<details open markdown="block">
  <summary>目次</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## バッジの凡例

| バッジ | 意味 |
|--------|------|
| <span class="badge badge-free">API不要</span> | 外部APIキーなしで動作 |
| <span class="badge badge-api">FMP必須</span> | FMP APIキーが必要 |
| <span class="badge badge-optional">FMP任意</span> | FMP APIキーがあると機能強化 |
| <span class="badge badge-optional">FINVIZ任意</span> | FINVIZ Eliteがあると高速化・精度向上 |
| <span class="badge badge-optional">Alpaca任意</span> | Alpacaはスキルの一部でのみ必要で、資格情報なしで使えるローカル経路があります |
| <span class="badge badge-api">Alpaca必須</span> | Alpaca証券口座が必要 |
| <span class="badge badge-workflow">ワークフロー</span> | 他スキルと連携するワークフロースキル |

---

## 運用ロールマトリクス

<!-- skills-index:start name="operational-roles-ja" -->
<!-- このマトリクスは skills-index.yaml から scripts/generate_catalog_from_index.py で自動生成されます。手動編集しないでください。 -->

| スキル | 運用ロール | standalone の理由 |
|---|---|---|
| `ashare-breadth` | `workflow_step` | — |
| `ashare-breakout-planner` | `workflow_step` | — |
| `ashare-canslim-lite` | `workflow_step` | — |
| `ashare-contrarian-gate` | `workflow_step` | — |
| `ashare-dividend-growth-pullback` | `workflow_step` | — |
| `ashare-dividend-screener` | `research_only` | — |
| `ashare-downtrend-duration` | `research_only` | — |
| `ashare-earnings-calendar` | `standalone` | None |
| `ashare-earnings-reaction` | `workflow_step` | — |
| `ashare-economic-calendar` | `standalone` | None |
| `ashare-episodic-pivot` | `workflow_step` | — |
| `ashare-etf-rotation` | `workflow_step` | — |
| `ashare-futures-crowding` | `workflow_step` | — |
| `ashare-global-signal` | `standalone` | None |
| `ashare-institutional-flow` | `standalone` | None |
| `ashare-kanchi-dividend-review-monitor` | `workflow_step` | — |
| `ashare-kanchi-dividend-sop` | `workflow_step` | — |
| `ashare-macro-regime` | `workflow_step` | — |
| `ashare-market-gate` | `workflow_step` | — |
| `ashare-market-top-detector` | `workflow_step` | — |
| `ashare-mover-study` | `workflow_step` | — |
| `ashare-news-reaction-failure` | `workflow_step` | — |
| `ashare-options-assistant` | `standalone` | None |
| `ashare-pair-trade` | `standalone` | Screens and analyzes A-share pair-trade candidates as a self-contained tool. |
| `ashare-pead-lite` | `workflow_step` | — |
| `ashare-position-sizer` | `workflow_step` | — |
| `ashare-stockbee-signals` | `workflow_step` | — |
| `ashare-theme-detector` | `workflow_step` | — |
| `ashare-vcp` | `workflow_step` | — |
| `backtest-expert` | `workflow_step` | — |
| `breadth-chart-analyst` | `standalone` | Directly analyzes user-supplied breadth charts without a workflow handoff. |
| `breakout-trade-planner` | `workflow_step` | — |
| `canslim-screener` | `workflow_step` | — |
| `contrarian-setup-gate` | `workflow_step` | — |
| `cot-contrarian-detector` | `workflow_step` | — |
| `crypto-regime-analyzer` | `standalone` | Provides an independent crypto regime assessment on demand. |
| `data-quality-checker` | `standalone` | Runs directly against a document before publication or review. |
| `dividend-growth-pullback-screener` | `workflow_step` | — |
| `downtrend-duration-analyzer` | `research_only` | — |
| `drawdown-circuit-breaker` | `workflow_step` | — |
| `dual-axis-skill-reviewer` | `workflow_step` | — |
| `earnings-calendar` | `standalone` | Fetches an earnings calendar as an independent event-planning utility. |
| `earnings-trade-analyzer` | `workflow_step` | — |
| `economic-calendar-fetcher` | `standalone` | Fetches economic events as an independent planning utility. |
| `edge-candidate-agent` | `workflow_step` | — |
| `edge-concept-synthesizer` | `internal_component` | — |
| `edge-hint-extractor` | `workflow_step` | — |
| `edge-pipeline-orchestrator` | `research_only` | — |
| `edge-signal-aggregator` | `standalone` | Directly consolidates selected local research outputs into a ranked dashboard. |
| `edge-strategy-designer` | `internal_component` | — |
| `edge-strategy-reviewer` | `internal_component` | — |
| `exit-manager` | `standalone` | Evaluates user-supplied long positions without broker execution or workflow handoffs. |
| `exposure-coach` | `workflow_step` | — |
| `finviz-screener` | `standalone` | Builds a screener URL directly from a user's standalone screening request. |
| `ftd-detector` | `standalone` | Runs an independent follow-through-day assessment when requested. |
| `futures-position-sizer` | `workflow_step` | — |
| `fxmacrodata-calendar` | `standalone` | Fetches official macro calendar data directly for event-risk planning. |
| `ibd-distribution-day-monitor` | `standalone` | Runs an independent distribution-day risk assessment for QQQ or SPY. |
| `institutional-flow-tracker` | `standalone` | Produces an independent institutional ownership and flow assessment on demand. |
| `kanchi-dividend-review-monitor` | `workflow_step` | — |
| `kanchi-dividend-sop` | `workflow_step` | — |
| `kanchi-dividend-us-tax-accounting` | `workflow_step` | — |
| `macro-regime-detector` | `workflow_step` | — |
| `manifoldbt-backtester` | `research_only` | — |
| `market-breadth-analyzer` | `workflow_step` | — |
| `market-environment-analysis` | `workflow_step` | — |
| `market-news-analyst` | `workflow_step` | — |
| `market-top-detector` | `workflow_step` | — |
| `mt5-robot-tester` | `research_only` | — |
| `news-reaction-failure-analyzer` | `workflow_step` | — |
| `options-strategy-advisor` | `standalone` | Provides self-contained options education, pricing, and scenario analysis. |
| `pair-trade-screener` | `standalone` | Screens and analyzes pair-trade candidates as a self-contained tool. |
| `parabolic-short-trade-planner` | `standalone` | Runs its own screening and conditional short-planning lifecycle. |
| `pead-screener` | `workflow_step` | — |
| `portfolio-manager` | `workflow_step` | — |
| `position-sizer` | `workflow_step` | — |
| `pre-trade-discipline-gate` | `workflow_step` | — |
| `residual-edge-analyzer` | `research_only` | — |
| `scenario-analyzer` | `workflow_step` | — |
| `sector-analyst` | `workflow_step` | — |
| `signal-postmortem` | `workflow_step` | — |
| `skill-designer` | `internal_component` | — |
| `skill-idea-miner` | `internal_component` | — |
| `skill-integration-tester` | `standalone` | Validates selected skill handoffs directly as a repository maintenance tool. |
| `stanley-druckenmiller-investment` | `workflow_step` | — |
| `stockbee-20pct-study` | `workflow_step` | — |
| `stockbee-episodic-pivot-analyzer` | `workflow_step` | — |
| `stockbee-exhaustion-hammer-screener` | `workflow_step` | — |
| `stockbee-momentum-burst-screener` | `workflow_step` | — |
| `stockbee-setup-fluency-trainer` | `workflow_step` | — |
| `strategy-pivot-designer` | `research_only` | — |
| `technical-analyst` | `workflow_step` | — |
| `theme-detector` | `workflow_step` | — |
| `trade-hypothesis-ideator` | `workflow_step` | — |
| `trade-performance-coach` | `workflow_step` | — |
| `trader-memory-core` | `workflow_step` | — |
| `trading-skills-navigator` | `standalone` | Acts as the direct user on-ramp that recommends, but does not join, workflows. |
| `uptrend-analyzer` | `workflow_step` | — |
| `us-market-bubble-detector` | `standalone` | Produces an independent market bubble-risk assessment on demand. |
| `us-stock-analysis` | `standalone` | Produces a self-contained research report for a requested US equity. |
| `us-undervalued-growth-screener` | `standalone` | Executes an end-to-end US GARP screen from a minimal request. In Claude Code it runs a local direct-FMP pipeline that keeps bulk payloads out of model context, then completes selected SEC/IR underwriting and publishes only a scope-correct audited result. |
| `value-dividend-screener` | `workflow_step` | — |
| `vcp-intraday-entry` | `standalone` | Optional alert/paper-review check on a frozen VCP plan; never submits orders and is deliberately not a workflow step. |
| `vcp-screener` | `workflow_step` | — |
| `volatility-target-sizer` | `standalone` | Sizing calculator on a user-supplied price CSV with no upstream or downstream workflow handoffs; it does not consume or produce other skills' reports. |
| `weekly-performance-digest` | `standalone` | Generates a standalone weekly digest from supplied closed-trade records. |
<!-- skills-index:end name="operational-roles-ja" -->

---

## 1. 銘柄スクリーニング

| スキル | 説明 | API要件 |
|--------|------|---------|
| **CANSLIM Screener** | William O'NeilのCANSLIM手法で成長株を7コンポーネントスコアリング。四半期決算、年次成長、新高値、需給、リーダーシップ、機関投資家、市場方向を分析 | <span class="badge badge-api">FMP必須</span> |
| **[A-share CANSLIM Lite]({{ '/ja/skills/ashare-canslim-lite/' | relative_url }})** | A株 CANSLIM-lite：akshare 業績レポートで C/A 利益成長・N 52週高値距離・S 売買回転率・L 120日相対強度を採点。M はマーケットゲート連動（HIGH/SEVERE で強制格下げ）。I（機関）は採点対象外。ベータ | <span class="badge badge-free">API不要</span> |
| **VCP Screener** | Mark MinerviniのVolatility Contraction Pattern を、S&P 500 か米国の上場株全体から検出。広い候補の層（ゆるめた VCP、カップ・ウィズ・ハンドル、急騰後の短いベース）、先に見る Focus List、今日の上抜けの表を出し、Finviz のチャートの URL も付く | <span class="badge badge-api">FMP必須</span> |
| **[A-share VCP Screener]({{ '/ja/skills/ashare-vcp/' | relative_url }})** | A株 VCP：ミネルヴィニのトレンドテンプレートとボラティリティ収縮（回撤の逐次縮小・出来高枯渇）をローカル日足で検出。買点・距離・ニアミス一覧付き。ベータ | <span class="badge badge-free">API不要</span> |
| **Stockbee Momentum Burst Screener** | Stockbee型の短期モメンタムバースト候補をスクリーニング。4%ブレイクアウト、ドルブレイクアウト、レンジ拡大トリガーをセットアップ品質・リスク幅で0-100点（A/B/Watch）評価。候補生成専用で technical-analyst / position-sizer に接続 | <span class="badge badge-api">FMP必須</span> <span class="badge badge-optional">ローカルJSON任意</span> |
| **[A-share Stockbee Signals]({{ '/ja/skills/ashare-stockbee-signals/' | relative_url }})** | A株 Stockbee シグナル：モメンタムバースト（4%突破・実体突破・レンジ拡大）+ 衰弱ハンマー（アンダーカット・リクレイム）。マーケットゲート連動（SEVERE で格下げ、HIGH で警告）。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Earnings Reaction Analyzer]({{ '/ja/skills/ashare-earnings-reaction/' | relative_url }})** | A株の決算後反応スコアリング：ギャップ25%、決算前トレンド30%、出来高20%、MA200 15%、MA5010%。A/B/C/D 格付け。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Episodic Pivot Screener]({{ '/ja/skills/ashare-episodic-pivot/' | relative_url }})** | A株エピソディック・ピボット：ギャップ≥3%、出来高≥2.5倍、事前レンジ≤20% のイベント型ブレイクアウトを検出。ベータ | <span class="badge badge-free">API不要</span> |
| **[Stockbee Exhaustion Hammer Screener]({{ '/ja/skills/stockbee-exhaustion-hammer-screener/' | relative_url }})** | Stockbee型の売り枯れハンマー候補をスクリーニング。流動性、直前モメンタム、押し目の深さ、undercut/reclaim、長い下ヒゲ、終値位置、ストップまでのリスクを評価する候補生成専用スキル | <span class="badge badge-api">FMP必須</span> <span class="badge badge-optional">ローカルJSON任意</span> |
| **Finviz Screener** | 自然言語（日本語/英語）でFinVizスクリーニング条件を構築。500以上のフィルターコードに対応し、Chromeで結果を表示。**テーマクロス検索**（30以上のテーマ × 268サブテーマ）で「AI × 物流」「データセンター × 電力」等のナラティブベース検索が可能 | <span class="badge badge-optional">FINVIZ任意</span> |
| **Value Dividend Screener** | 高配当バリュー株をスクリーニング。P/E、P/B、配当利回り、3年成長トレンドで多段階フィルタリング | <span class="badge badge-api">FMP必須</span> <span class="badge badge-optional">FINVIZ推奨</span> |
| **[US Undervalued Growth Screener]({{ '/ja/skills/us-undervalued-growth-screener/' | relative_url }})** | Claude Code向け米国中小型GARPスクリーナー。FMP直接取得パイプラインとローカルキャッシュ、FY1予想正規化、流動性検証、フォワード同一基準バリュエーション、SBC調整FCF、公開前監査、自己完結型エビデンスバンドル | <span class="badge badge-optional">FMP推奨</span> |
| **Dividend Growth Pullback Screener** | 年間配当成長12%以上の高品質配当成長株で、RSI 40以下のプルバック中の銘柄を検出 | <span class="badge badge-api">FMP必須</span> <span class="badge badge-optional">FINVIZ推奨</span> |
| **Earnings Trade Analyzer** | 直近決算銘柄を5要素加重スコアリング（ギャップ、トレンド、出来高、MA200、MA50）でA-Dグレード評価 | <span class="badge badge-api">FMP必須</span> |
| **PEAD Screener** | 決算ギャップアップ銘柄のPost-Earnings Announcement Drift パターンを週足分析。MONITORING→SIGNAL_READY→BREAKOUTのステージ管理 | <span class="badge badge-api">FMP必須</span> |
| **[A-share PEAD Lite]({{ '/ja/skills/ashare-pead-lite/' | relative_url }})** | A株 PEAD-lite：akshare 業績レポートの公告日でイベントを特定し、反応率1–13%でフィルタ。MONITORING/PULLBACK/BREAKOUT/EXPIRED のステージ管理とサプライズ・反応・ドリフト・構造の採点。ベータ | <span class="badge badge-free">API不要</span> |
| **FTD Detector** | William O'Neilの手法でFollow-Through Day シグナルを検出。市場底打ち確認のためのデュアルインデックス追跡 | <span class="badge badge-api">FMP必須</span> |
| **Institutional Flow Tracker** | 13F SEC提出書類で機関投資家の蓄積・分配パターンを追跡。スーパーインベスター重み付き品質フレームワーク | <span class="badge badge-api">FMP必須</span> |

---

## 2. マーケット分析

| スキル | 説明 | API要件 |
|--------|------|---------|
| **Sector Analyst** | セクター・業種パフォーマンスチャートを分析し、マーケットサイクル理論に基づくローテーションパターンを評価 | <span class="badge badge-free">API不要</span> |
| **Breadth Chart Analyst** | S&P 500ブレッドインデックスと上昇トレンド比率チャートで市場の健全性を診断 | <span class="badge badge-free">API不要</span> |
| **Technical Analyst** | 週足チャートの純粋テクニカル分析。トレンド、サポート/レジスタンス、チャートパターン、モメンタム指標を識別 | <span class="badge badge-optional">FMP任意</span> |
| **[Market News Analyst]({{ '/ja/skills/market-news-analyst/' | relative_url }})** | WebSearch/WebFetchで過去10日間のニュースを収集。定量的インパクトスコアリングでランキング | <span class="badge badge-free">API不要</span> |
| **Market Environment Analysis** | グローバルマクロブリーフィング。株式指数、為替、コモディティ、金利、センチメントを網羅 | <span class="badge badge-free">API不要</span> |
| **[Market Breadth Analyzer]({{ '/ja/skills/market-breadth-analyzer/' | relative_url }})** | TraderMontyの公開CSVデータで6コンポーネントスコアリング（0-100）の市場幅評価 | <span class="badge badge-free">API不要</span> |
| **Uptrend Analyzer** | 約2,800銘柄・11セクターの上昇トレンド比率を5コンポーネント複合スコアで診断 | <span class="badge badge-free">API不要</span> |
| **Macro Regime Detector** | クロスアセット比率分析で構造的マクロレジーム転換（1-2年ホライズン）を検出 | <span class="badge badge-optional">FMP任意</span> |
| **[US Market Bubble Detector]({{ '/ja/skills/us-market-bubble-detector/' | relative_url }})** | ミンスキー/キンドルバーガーフレームワークの8指標バブルメーター。ステージ別プレイブック付き | <span class="badge badge-free">API不要</span> |
| **Market Top Detector** | O'NeilのDistribution Days、MinerviniのLeading Stock劣化、Defensive Rotationで天井確率を検出 | <span class="badge badge-api">FMP必須</span> |
| **[IBD Distribution Day Monitor]({{ '/ja/skills/ibd-distribution-day-monitor/' | relative_url }})** | QQQ/SPYのIBD式Distribution Dayを日次検出。25セッション失効・5%上昇無効化を追跡し、d5/d15/d25クラスタからNORMAL/CAUTION/HIGH/SEVERE判定とTQQQ/QQQエクスポージャ推奨を生成 | <span class="badge badge-api">FMP必須</span> |
| **[Downtrend Duration Analyzer]({{ '/ja/skills/downtrend-duration-analyzer/' | relative_url }})** | 過去の下落トレンド期間（ピーク→トラフ）を分析し、セクター・時価総額別のインタラクティブヒストグラムを生成 | <span class="badge badge-api">FMP必須</span> |
| **[A-share Downtrend Duration]({{ '/ja/skills/ashare-downtrend-duration/' | relative_url }})** | A株下落デュレーション分析：ローリング窓のピーク/トラフ検出で調整区間（下落幅≥5%、3営業日以上）を識別し、時価総額層別の期間分布を出力。ベータ | <span class="badge badge-free">API不要</span> |
| **[COT Contrarian Detector]({{ '/ja/skills/cot-contrarian-detector/' | relative_url }})** | COT Indexにより65のCFTC先物市場における大口投機筋の偏ったポジションを検出。ジェイソン・シャピロ式逆張り手法のステップ1 | <span class="badge badge-api">FMP必須</span> |
| **[News Reaction Failure Analyzer]({{ '/ja/skills/news-reaction-failure-analyzer/' | relative_url }})** | モンテカルロ検証済みのドリフト有意性検定により、偏った市場が好材料に反応しなかったかを判定。ジェイソン・シャピロ式逆張り手法のステップ2 | <span class="badge badge-api">FMP必須</span> |
| **[Contrarian Setup Gate]({{ '/ja/skills/contrarian-setup-gate/' | relative_url }})** | 偏りポジション・ニュースフェイリュア・価格アクションの3判定をフェイルクローズドな優先順位付き状態遷移マシンで統合し、ジェイソン・シャピロ式逆張り手法の判断中枢を担う。ベータ版、完全オフライン計算 | <span class="badge badge-free">API不要</span> |
| **[Crypto Regime Analyzer]({{ '/ja/skills/crypto-regime-analyzer/' | relative_url }})** | 無料・キー不要の公開データ6要素から暗号資産市場のレジーム健全性を定量化。オフラインスナップショットにも対応 | <span class="badge badge-free">API不要</span> |
| **[A-share Market Gate]({{ '/ja/skills/ashare-market-gate/' | relative_url }})** | A株マーケットゲート：IBD 分布日モニタリング + オニール FTD 検出（上証指数・創業板・科創50）。NORMAL/CAUTION/HIGH/SEVERE レベルと新規ポジション上限を出力。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Market Top Detector]({{ '/ja/skills/ashare-market-top-detector/' | relative_url }})** | A株の天井リスク合成：ゲート + ブレッドス + スタイルローテーション + 分布日から LOW/MEDIUM/HIGH/EXTREME を算出。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Macro Regime Detector]({{ '/ja/skills/ashare-macro-regime/' | relative_url }})** | A株マクロレジーム：CSI300トレンド・大小型・成長価値・10年債利回り・期間スプレッド・出来高の6因子投票で RISK_ON/NEUTRAL/RISK_OFF。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share News Reaction Failure Analyzer]({{ '/ja/skills/ashare-news-reaction-failure/' | relative_url }})** | A株「好材料に反応しない」検出：決算公告をイベントに、事前60日上昇を混雑代理としてCSI300比の反応不足を採点。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Institutional Flow Tracker]({{ '/ja/skills/ashare-institutional-flow/' | relative_url }})** | A株の機関資金：龍虎榜の機関ネット買い＋四半期の機関持株比率変化＋株主数集中度で STRONG/NEUTRAL/WEAK。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Global Signal]({{ '/ja/skills/ashare-global-signal/' | relative_url }})** | A株寄り前の海外シグナル：米国前場（ダウ/S&P/ナスダック）＋日韓台の寄り付きを合成し、RISK_ON/SOFT_OFF/RISK_OFF/PANIC/SELL_BIAS/CAUTIOUS/NEUTRAL を出力。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Futures Crowding Detector]({{ '/ja/skills/ashare-futures-crowding/' | relative_url }})** | A株株価指数先物の混雑度（COT代替）：IF/IC/IH/IM の建玉分位・ベーシス・QVIX分位から EXTREME_FEAR/CROWDED_SHORT/CROWDED_LONG/NEUTRAL。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share ETF Rotation Ranker]({{ '/ja/skills/ashare-etf-rotation/' | relative_url }})** | A株ETFローテーション：寬基・業種・スタイル・債券・金・海外の23本を20/60/120日リターン・CSI300比・MAトレンドで採点し、LEADING/EMERGING/FADING/WEAK と攻守レジームを出力。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Breadth Dashboard]({{ '/ja/skills/ashare-breadth/' | relative_url }})** | A株市場ブレッドス：MA20/50/200 上の割合、騰落レシオ、52週高値/安値から0-100のブレッドスコア（STRONG/NEUTRAL/WEAK/PANIC）を算出し、マーケットゲートとクロスチェック。ベータ | <span class="badge badge-free">API不要</span> |

---

## 3. テーマ・戦略

| スキル | 説明 | API要件 |
|--------|------|---------|
| **Theme Detector** | FINVIZの業種データで上昇・下落テーマを3次元スコアリング（Heat、Lifecycle、Confidence）で検出 | <span class="badge badge-optional">FMP任意</span> <span class="badge badge-optional">FINVIZ推奨</span> |
| **[A-share Theme Detector]({{ '/ja/skills/ashare-theme-detector/' | relative_url }})** | A株テーマ強度：自前のテーマ構成銘柄とローカル日足から20/60日リターン中央値＋MA50幅を計算し、LEADING/EMERGING/FADING/WEAK を判定。リード銘柄付き。ベータ | <span class="badge badge-free">API不要</span> |
| **[Scenario Analyzer]({{ '/ja/skills/scenario-analyzer/' | relative_url }})** | ニュースヘッドラインから18ヶ月シナリオ分析。1次・2次・3次影響と推奨銘柄を生成 | <span class="badge badge-free">API不要</span> |
| **[Backtest Expert]({{ '/ja/skills/backtest-expert/' | relative_url }})** | 戦略仮説のパラメータ堅牢性検証、ウォークフォワード検証を含むプロフェッショナルグレード検証フレームワーク | <span class="badge badge-free">API不要</span> |
| **[manifoldbt Backtester]({{ '/ja/skills/manifoldbt-backtester/' | relative_url }})** | Runs a declarative strategy spec over OHLCV bars with the manifoldbt Rust engine and emits the eight inputs backtest-expert scores _(EN, awaiting translation)_ | <span class="badge badge-free">API不要</span> |
| **[MT5 Robot Tester]({{ '/ja/skills/mt5-robot-tester/' | relative_url }})** | ローカルのMetaTrader 5 EAを再開可能な3ラウンドで一括検証し、上書きを防ぐファイル処理、決定論的ゲート、実行間学習を提供。Windows、MT5、EAファイル、ブローカーのtick dataが必要 | <span class="badge badge-free">API不要</span> |
| **[Stockbee 20% Study]({{ '/ja/skills/stockbee-20pct-study/' | relative_url }})** | +20% / -20% mover のモデルブックを日次で作成し、カタリスト、チャート文脈、将来リターン、コホート傾向を研究用に整理。売買シグナルではなく仮説作成専用 | <span class="badge badge-api">FMP必須</span> <span class="badge badge-optional">ローカルJSON任意</span> |
| **[A-share Limit-Up Mover Study]({{ '/ja/skills/ashare-mover-study/' | relative_url }})** | A株ストップ高研究：板別（10%/20%/30%）のストップ高イベントを直近窓で検出し、翌日ギャップ・翌日リターン・5日間の結果を板別と時価総額層で集計。研究用途のみ。ベータ | <span class="badge badge-free">API不要</span> |
| **Options Strategy Advisor** | Black-Scholesモデルで理論価格・グリークス算出。17以上のオプション戦略を教育的に解説 | <span class="badge badge-optional">FMP任意</span> |
| **Pair Trade Screener** | 共和分検定でペアトレード機会を検出。ヘッジ比率、半減期、z-scoreシグナルを算出 | <span class="badge badge-api">FMP必須</span> |
| **[A-share Pair Trade Screener]({{ '/ja/skills/ashare-pair-trade/' | relative_url }})** | A株ペアトレード：対数価格の相関・簡易ADF共和分・スプレッドz-score・半減期を流動性プール内で検証。LONG/SHORT_SPREAD シグナルと単一ペア分析。ベータ | <span class="badge badge-free">API不要</span> |
| **Stanley Druckenmiller Investment** | ドラッケンミラーの投資哲学をエンコード。マクロポジショニング、非対称リスク/リターン評価 | <span class="badge badge-free">API不要</span> |
| **Strategy Pivot Designer** | バックテスト停滞時に構造的に異なる戦略ピボット案を生成。4つの決定論的トリガーで局所最適を脱出 | <span class="badge badge-free">API不要</span> |

---

## 4. ポートフォリオ・執行

| スキル | 説明 | API要件 |
|--------|------|---------|
| **[Exit Manager]({{ '/ja/skills/exit-manager/' | relative_url }})** | 保存した買いポジションの決済ルールを評価し、発注せずに判定と理由を出力。 | <span class="badge badge-free">API不要</span> |
| **Portfolio Manager** | Alpaca MCP Serverでリアルタイム保有データを取得。資産配分、リスク指標、HOLD/ADD/TRIM/SELL推奨を生成 | <span class="badge badge-optional">Alpaca任意</span> |
| **[Trader Memory Core]({{ '/ja/skills/trader-memory-core/' | relative_url }})** | 投資仮説のライフサイクルを永続追跡。スクリーナー出力をIDEAとして登録し、ENTRY_READY→ACTIVE→CLOSEDのステート遷移、ポジションサイジング付与、レビュースケジュール、MAE/MFE付きポストモーテム生成をサポート | <span class="badge badge-optional">FMP任意</span> |
| **[Trade Performance Coach]({{ '/ja/skills/trade-performance-coach/' | relative_url }})** | クローズドトレード・部分クローズ・月次集計をプロセス／リスク／執行／行動パターン／レビュー品質の5軸でレビューし、OK/WARN/REVIEW_REQUIRED/RULE_VIOLATION/COOL_DOWN の verdict と次セッション運用ルール、人間判断ゲートを生成するポストトレードコーチ。Beta。 | <span class="badge badge-free">API不要</span> |
| **[Drawdown Circuit Breaker]({{ '/ja/skills/drawdown-circuit-breaker/' | relative_url }})** | trader-memory-coreの状態を読み、実現損益・連敗・週次/月次ドローダウンから TRADING_ALLOWED / COOLDOWN / HALTED を返す口座レベルの新規リスクゲート | <span class="badge badge-free">API不要</span> |
| **[Weekly Performance Digest]({{ '/ja/skills/weekly-performance-digest/' | relative_url }})** | クローズドトレードから週次パフォーマンスサマリを生成。勝率・期待値・プロフィットファクター・Rマルチプル・MAE/MFE と、ソーススキル／エグジット理由／テシスタイプ／セクター／メカニズム別の勝敗パターン分析を出力。ローカル計算のみ | <span class="badge badge-free">API不要</span> |
| **[Position Sizer]({{ '/ja/skills/position-sizer/' | relative_url }})** | Fixed Fractional、ATRベース、Kelly Criterionの3手法でリスクベースポジションサイズを計算 | <span class="badge badge-free">API不要</span> |
| **[Futures Position Sizer]({{ '/ja/skills/futures-position-sizer/' | relative_url }})** | 方向・エントリー・ストップから先物のコントラクト数を計算。検証済みの23銘柄契約仕様テーブル（乗数・ティックサイズ・ティック価値）を使用し、明示フラグまたはcontrarian-setup-gateのREADY_FOR_PLAN引き継ぎに対応。Beta。オフラインで動作 | <span class="badge badge-free">API不要</span> |
| **[Volatility Target Sizer]({{ '/ja/skills/volatility-target-sizer/' | relative_url }})** | 利用者が用意した価格 CSV から、目標ボラティリティに合わせた保有比率と売買数量を計算。上限、売買不要バンド、任意のトレンド倍率、固定ウェイトのポートフォリオモードを備える。保有比率の算術のみで、すべてのパラメータは利用者の入力。ローカル計算のみ | <span class="badge badge-free">API不要</span> |
| **[Breakout Trade Planner]({{ '/ja/skills/breakout-trade-planner/' | relative_url }})** | VCPスクリーナー出力からミネルヴィニ式ブレイクアウトトレードプランを生成。worst-case entryベースのGate、stop-limit bracketテンプレート（pre_place / post_confirm）、ポートフォリオヒート管理 | <span class="badge badge-free">API不要</span> |
| **[A-share Breakout Trade Planner]({{ '/ja/skills/ashare-breakout-planner/' | relative_url }})** | VCP出力からA株のブレイクアウト計画（buy-stop 買点・混合锚定損切・2R/3R・単元株数・ゲート上限）を生成。T+1 注意付き。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Position Sizer]({{ '/ja/skills/ashare-position-sizer/' | relative_url }})** | A株のポジションサイジング：100株単元、上限、10/20/30%板のストップ高安値、手数料・印紙税・移管費の試算。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Contrarian Setup Gate]({{ '/ja/skills/ashare-contrarian-gate/' | relative_url }})** | A株逆張りゲート：「好材料不発」シグナル＋イベント後プライスアクションで READY/WATCH/REJECT を判定。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share ETF Options Assistant]({{ '/ja/skills/ashare-options-assistant/' | relative_url }})** | A株ETFオプション補助：5指数のQVIXレジーム＋50ETFオプションのATMストラドル費用・損益分岐（put-call parity）。ベータ | <span class="badge badge-free">API不要</span> |
| **[VCP Intraday Entry]({{ '/ja/skills/vcp-intraday-entry/' | relative_url }})** | 凍結した日足の VCP プランを、確定済みの米国 5 分足と同じ時間枠の相対出来高で確認します（ピボット超えの終値、レンジ上位 40%、RVOL 1.5 倍以上）。オフラインの signal と replay、アラートのみの live モードがあり、発注はしません。Beta | <span class="badge badge-free">API不要</span> |
| **[Parabolic Short Trade Planner]({{ '/ja/skills/parabolic-short-trade-planner/' | relative_url }})** | Parabolic Short 候補の日次スクリーナー（5因子加重スコア）と寄り前プラン生成器。候補ごとに3種類のトリガー（5min ORL ブレイク / First Red 5-min / VWAP fail）を条件付きプランとして出力。Alpaca ETB-only ショート確認は `requests` 直叩き（SDK 非依存）、SEC Rule 201 SSR トラッカー、blocking / advisory 分離型 manual confirmation | <span class="badge badge-api">FMP必須</span> <span class="badge badge-optional">Alpaca任意</span> |
| **[Exposure Coach]({{ '/ja/skills/exposure-coach/' | relative_url }})** | ブレッド、レジーム、トップリスク、フローの各スキル出力を統合し、エクスポージャー上限（0-100%）、グロース/バリュー傾斜、NEW_ENTRY_ALLOWED / REDUCE_ONLY / CASH_PRIORITY推奨を含むマーケットポスチャーサマリーを生成 | <span class="badge badge-free">API不要</span> |
| **[US Stock Analysis]({{ '/ja/skills/us-stock-analysis/' | relative_url }})** | ファンダメンタル、テクニカル、同業比較を網羅した包括的米国株リサーチアシスタント | <span class="badge badge-free">API不要</span> |
| **Earnings Calendar** | FMP APIで今後の決算発表を取得。時価総額$2B以上の中大型株に焦点 | <span class="badge badge-api">FMP必須</span> |
| **[A-share Earnings Calendar]({{ '/ja/skills/ashare-earnings-calendar/' | relative_url }})** | A株決算カレンダー：cninfo の予約・変更・実績開示日（年報/半年報）と四半期の法定期限。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Economic Calendar]({{ '/ja/skills/ashare-economic-calendar/' | relative_url }})** | A株マクロカレンダー：PMI・CPI/PPI・貿易・金融・実体経済・LPR・GDP の慣例発表日を生成（週末は翌営業日）。最新値付きオプション。ベータ | <span class="badge badge-free">API不要</span> |
| **Economic Calendar Fetcher** | FMP APIで7-90日間の経済イベントを取得。インパクト評価付き時系列レポート | <span class="badge badge-api">FMP必須</span> |
| **[FXMacroData Calendar]({{ '/ja/skills/fxmacrodata-calendar/' | relative_url }})** | FXMacroDataを使い公式ソースのマクロ発表カレンダーイベントを取得。トレードプランニングとイベントリスクフィルタに利用。USDの公開カレンダー行はキーなしで動作。Beta | <span class="badge badge-free">API不要</span> <span class="badge badge-optional">FXMacroDataキー任意</span> |
| **[Pre-Trade Discipline Gate]({{ '/ja/skills/pre-trade-discipline-gate/' | relative_url }})** | 注文計画を進める前に決定論的な事前チェックリストとフェイルクローズド判断ゲートを適用 | <span class="badge badge-free">API不要</span> |

---

## 5. 配当投資

| スキル | 説明 | API要件 |
|--------|------|---------|
| **Kanchi Dividend SOP** | かんち式5ステップを米国株向け再現可能ワークフローに変換。閾値表、評価基準、銘柄メモテンプレを収録 | <span class="badge badge-optional">FMP推奨</span> |
| **Kanchi Dividend Review Monitor** | T1-T5トリガーで異常検知。OK/WARN/REVIEWの機械判定で強制点検キューを生成 | <span class="badge badge-optional">FMP推奨</span> |
| **Kanchi Dividend US Tax Accounting** | qualified/ordinaryの前提整理、保有期間チェック、口座配置の意思決定を支援 | <span class="badge badge-free">API不要</span> |
| **[A-share Dividend Screener]({{ '/ja/skills/ashare-dividend-screener/' | relative_url }})** | A株配当スクリーナー：akshare 配当履歴で連続配当年数と配当利回りを検証（デフォルト：連続≥3年、利回り≥2%）。A/B/C 格付け + マーケットゲート連動。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Dividend Growth Pullback Screener]({{ '/ja/skills/ashare-dividend-growth-pullback/' | relative_url }})** | A株の増配×押し目：配当2年CAGR・利回り・RSI押し目で筛选し、成長/利回り/押し目の3軸採点。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Kanchi Dividend SOP]({{ '/ja/skills/ashare-kanchi-dividend-sop/' | relative_url }})** | A株かんち式配当SOP：利回り・継続性・品質・バリュエーション・押し目買値の5ステップ。PASS/WAIT_ENTRY/REVIEW/REJECT。ベータ | <span class="badge badge-free">API不要</span> |
| **[A-share Kanchi Dividend Review Monitor]({{ '/ja/skills/ashare-kanchi-dividend-review-monitor/' | relative_url }})** | A株配当レビュー：減配・利回り低下・品質悪化・破位・開示欠落のT1-T5で OK/WARN/REVIEW キューを生成。ベータ | <span class="badge badge-free">API不要</span> |

---

## 6. エッジリサーチパイプライン

| スキル | 説明 | API要件 |
|--------|------|---------|
| **Edge Candidate Agent** | 日次マーケット観察をリサーチチケットに変換。`strategy.yaml` + `metadata.json`をエクスポート | <span class="badge badge-optional">FMP任意</span> |
| **Edge Hint Extractor** | マーケットサマリーとアノマリーからヒントを抽出し `hints.yaml` を生成 | <span class="badge badge-free">API不要</span> |
| **Edge Concept Synthesizer** | リサーチチケットとヒントからエッジコンセプトを統合し `edge_concepts.yaml` を生成 | <span class="badge badge-free">API不要</span> |
| **Edge Strategy Designer** | エッジコンセプトから戦略ドラフト（`strategy_drafts/*.yaml`）を設計 | <span class="badge badge-free">API不要</span> |
| **Edge Strategy Reviewer** | 戦略ドラフトを8基準（C1-C8）で評価。PASS/REVISE/REJECT判定とエクスポート適格性を決定 | <span class="badge badge-free">API不要</span> |
| **Edge Pipeline Orchestrator** | エッジ研究パイプライン全体をエンドツーエンドでオーケストレーション。レビュー→修正フィードバックループ付き | <span class="badge badge-free">API不要</span> |
| **Edge Signal Aggregator** | edge-candidate-agent、theme-detector、sector-analyst、institutional-flow-trackerの出力を重み付け・重複排除・矛盾処理して確信度順ダッシュボードを生成 | <span class="badge badge-free">API不要</span> |
| **[Signal Postmortem]({{ '/ja/skills/signal-postmortem/' | relative_url }})** | エッジパイプラインやスクリーナーのシグナル結果を記録・分析。TRUE_POSITIVE/FALSE_POSITIVE/REGIME_MISMATCH分類、edge-signal-aggregatorへのウェイトフィードバック、スキル改善バックログ生成 | <span class="badge badge-optional">FMP任意</span> |
| **[Residual Edge Analyzer]({{ '/ja/skills/residual-edge-analyzer/' | relative_url }})** | 戦略のリターン系列を、宣言したベースライン・エクスポージャーと残差エッジに分解。HAC推定を用いたOLSアトリビューション、ローリング安定性、代替ベースライン感応度、レジーム別内訳を出力し、市場・モメンタム・セクターへの連動を超えた独自アルファの有無を判定 | <span class="badge badge-free">API不要</span> |

---

## 7. 品質・ワークフロー

| スキル | 説明 | API要件 |
|--------|------|---------|
| **Data Quality Checker** | マーケット分析ドキュメントの価格スケール、日付曜日、配分合計、単位の不整合を検証 | <span class="badge badge-free">API不要</span> |
| **Dual Axis Skill Reviewer** | デュアルアクシス方式でスキル品質をレビュー。決定論的オートスコアリング + オプションLLMレビュー | <span class="badge badge-free">API不要</span> |
| **Skill Designer** | 構造化されたアイデア仕様からClaudeスキルを設計。SKILL.md、references、scripts、testsを含む完全なスキルディレクトリを生成 | <span class="badge badge-free">API不要</span> |
| **Skill Idea Miner** | Claude Codeセッションログからスキルアイデア候補を抽出・スコアリング・バックログ化 | <span class="badge badge-free">API不要</span> |
| **Skill Integration Tester** | CLAUDE.mdで定義されたマルチスキルワークフローをスキル存在、データ契約互換性、ハンドオフ整合性の観点で検証 | <span class="badge badge-free">API不要</span> |
| **[Trade Hypothesis Ideator]({{ '/ja/skills/trade-hypothesis-ideator/' | relative_url }})** | 取引記録から仮説に優先順位を付けるほか、目的に沿った戦略の設計や研究仕様の検査も可能。仕様を参照するカードはYAMLに変換できません。 | <span class="badge badge-free">API不要</span> |
| **[Stockbee Episodic Pivot Analyzer]({{ '/ja/skills/stockbee-episodic-pivot-analyzer/' | relative_url }})** | エピソディックピボット候補のカタリスト、価格、出来高、フォロースルーの根拠を分析 | <span class="badge badge-optional">FMP任意</span> |
| **[Stockbee Setup Fluency Trainer]({{ '/ja/skills/stockbee-setup-fluency-trainer/' | relative_url }})** | ローカル事例からStockbeeセットアップ認識を反復練習し、必要に応じてFMPデータで補強 | <span class="badge badge-optional">FMP任意</span> |
| **[Trading Skills Navigator]({{ '/ja/skills/trading-skills-navigator/' | relative_url }})** | オンランプ。自然言語のトレード目標から最適なワークフロー・スキルセット・API要件・セットアップ手順を推奨。決定論的レコメンダーと「該当ワークフロー未提供」の正直なギャップ提示。API不要・初心者向けパス対応 | <span class="badge badge-free">API不要</span> |
| **Weekly Trade Strategy** | 週次トレード戦略の構造化テンプレートとワークフロー | <span class="badge badge-workflow">ワークフロー</span> |

---

## どのスキルを使うべき？

目的に応じた推奨スキルを紹介します。

### グロース株を見つけたい

- **CANSLIM Screener** - O'Neilの手法で成長株をスコアリング
- **VCP Screener** - Minerviniのボラティリティ収縮パターンを検出
- **FinViz Screener** - 自然言語で自由にグロース条件を指定

### 配当収入がほしい

- **[US Undervalued Growth Screener]({{ '/ja/skills/us-undervalued-growth-screener/' | relative_url }})** - 米国中小型株の監査付きGARPスクリーニング
- **Value Dividend Screener** - 高配当バリュー株をスクリーニング
- **Dividend Growth Pullback Screener** - 増配株のプルバック買い機会を検出
- **Kanchi Dividend SOP** - かんち式5ステップで体系的に配当株を選定

### 市場環境を把握したい

- **Breadth Chart Analyst** - 市場幅の健全性を診断
- **Sector Analyst** - セクターローテーションのパターンを評価
- **Market Environment Analysis** - グローバルマクロの包括的ブリーフィング
- **Uptrend Analyzer** - 上昇トレンド比率で市場幅の健全性を定量化

### テーマ投資をしたい

- **Theme Detector** - 上昇・下落テーマを3次元スコアリングで検出
- **FinViz Screener** - AIテーマ、サイバーセキュリティ等のテーマフィルターが利用可能

### 決算モメンタムを狙いたい

- **Earnings Trade Analyzer** - 決算リアクションを5要素でスコアリング
- **PEAD Screener** - 決算後のプルバック→ブレイクアウトパターンを検出
- **Earnings Calendar** - 今後の決算日を時系列で把握

### 戦略を検証したい

- **[Backtest Expert]({{ '/ja/skills/backtest-expert/' | relative_url }})** - 戦略仮説のプロフェッショナルグレード検証
- **[manifoldbt Backtester]({{ '/ja/skills/manifoldbt-backtester/' | relative_url }})** - Executes a strategy spec and produces the metrics backtest-expert scores _(EN, awaiting translation)_
- **Strategy Pivot Designer** - 停滞した戦略から新しいアプローチを生成

### ポートフォリオを管理したい

- **Portfolio Manager** - リアルタイム保有分析とリバランス推奨
- **[Position Sizer]({{ '/ja/skills/position-sizer/' | relative_url }})** - リスクベースのポジションサイズ計算
- **[Futures Position Sizer]({{ '/ja/skills/futures-position-sizer/' | relative_url }})** - 乗数とティック価値を考慮した先物コントラクト数の計算
- **[Volatility Target Sizer]({{ '/ja/skills/volatility-target-sizer/' | relative_url }})** - 選んだ目標ボラティリティに合わせた保有比率と売買数量の計算（利用者の CSV、算術のみ）
- **[Trader Memory Core]({{ '/ja/skills/trader-memory-core/' | relative_url }})** - 仮説登録からポストモーテムまで永続的にトラッキング

---

## API要件マトリクス

| スキル | FMP | FINVIZ Elite | Alpaca |
|-------|-----|--------------|--------|
| Exit Manager | - | - | - |
| Backtest Expert | - | - | - |
| Breadth Chart Analyst | - | - | - |
| Breakout Trade Planner | - | - | - |
| CANSLIM Screener | 必須 | - | - |
| Contrarian Setup Gate | - | - | - |
| COT Contrarian Detector | 必須 | - | - |
| Crypto Regime Analyzer | - | - | - |
| Data Quality Checker | - | - | - |
| Dividend Growth Pullback Screener | 必須 | 推奨 | - |
| Downtrend Duration Analyzer | 必須 | - | - |
| Drawdown Circuit Breaker | - | - | - |
| Dual Axis Skill Reviewer | - | - | - |
| Earnings Calendar | 必須 | - | - |
| Earnings Trade Analyzer | 必須 | - | - |
| Economic Calendar Fetcher | 必須 | - | - |
| FXMacroData Calendar | - | - | - |
| Edge Candidate Agent | 任意 | - | - |
| Edge Concept Synthesizer | - | - | - |
| Edge Hint Extractor | - | - | - |
| Edge Pipeline Orchestrator | - | - | - |
| Edge Signal Aggregator | - | - | - |
| Edge Strategy Designer | - | - | - |
| Edge Strategy Reviewer | - | - | - |
| Exposure Coach | - | - | - |
| Finviz Screener | - | 任意 | - |
| FTD Detector | 必須 | - | - |
| Futures Position Sizer | - | - | - |
| IBD Distribution Day Monitor | 必須 | - | - |
| Institutional Flow Tracker | 必須 | - | - |
| Kanchi Dividend Review Monitor | 推奨 | - | - |
| Kanchi Dividend SOP | 推奨 | - | - |
| Kanchi Dividend US Tax Accounting | - | - | - |
| Macro Regime Detector | 任意 | - | - |
| manifoldbt Backtester | - | - | - |
| Market Breadth Analyzer | - | - | - |
| Market Environment Analysis | - | - | - |
| Market News Analyst | - | - | - |
| Market Top Detector | 必須 | - | - |
| MT5 Robot Tester | - | - | - |
| News Reaction Failure Analyzer | 必須 | - | - |
| Options Strategy Advisor | 任意 | - | - |
| Pair Trade Screener | 必須 | - | - |
| Parabolic Short Trade Planner | 必須 | - | 任意 |
| PEAD Screener | 必須 | - | - |
| Portfolio Manager | - | - | 任意 |
| Position Sizer | - | - | - |
| Pre-Trade Discipline Gate | - | - | - |
| Residual Edge Analyzer | - | - | - |
| Scenario Analyzer | - | - | - |
| Sector Analyst | - | - | - |
| Signal Postmortem | 任意 | - | - |
| Skill Designer | - | - | - |
| Skill Idea Miner | - | - | - |
| Skill Integration Tester | - | - | - |
| Stanley Druckenmiller Investment | - | - | - |
| Stockbee 20% Study | 必須 | - | - |
| Stockbee Episodic Pivot Analyzer | 任意 | - | - |
| Stockbee Exhaustion Hammer Screener | 必須 | - | - |
| Stockbee Momentum Burst Screener | 必須 | - | - |
| Stockbee Setup Fluency Trainer | 任意 | - | - |
| Strategy Pivot Designer | - | - | - |
| Technical Analyst | 任意 | - | - |
| Theme Detector | 任意 | 推奨 | - |
| Trade Hypothesis Ideator | - | - | - |
| Trade Performance Coach | - | - | - |
| Trader Memory Core | 任意 | - | - |
| Trading Skills Navigator | - | - | - |
| Uptrend Analyzer | - | - | - |
| US Market Bubble Detector | - | - | - |
| US Stock Analysis | - | - | - |
| US Undervalued Growth Screener | 推奨 | - | - |
| Value Dividend Screener | 必須 | 推奨 | - |
| VCP Intraday Entry | - | - | - |
| VCP Screener | 必須 | - | - |
| Volatility Target Sizer | - | - | - |
| Weekly Performance Digest | - | - | - |
| A-share Market Gate | - | - | - |
| A-share Downtrend Duration | - | - | - |
| A-share Stockbee Signals | - | - | - |
| A-share Dividend Screener | - | - | - |
| A-share CANSLIM Lite | - | - | - |
| A-share Pair Trade Screener | - | - | - |
| A-share Theme Detector | - | - | - |
| A-share PEAD Lite | - | - | - |
| A-share Limit-Up Mover Study | - | - | - |
| A-share VCP Screener | - | - | - |
| A-share Breadth Dashboard | - | - | - |
| A-share Earnings Reaction Analyzer | - | - | - |
| A-share Episodic Pivot Screener | - | - | - |
| A-share Market Top Detector | - | - | - |
| A-share Breakout Trade Planner | - | - | - |
| A-share Position Sizer | - | - | - |
| A-share Earnings Calendar | - | - | - |
| A-share Dividend Growth Pullback Screener | - | - | - |
| A-share Kanchi Dividend SOP | - | - | - |
| A-share Kanchi Dividend Review Monitor | - | - | - |
| A-share Macro Regime Detector | - | - | - |
| A-share Economic Calendar | - | - | - |
| A-share News Reaction Failure Analyzer | - | - | - |
| A-share Contrarian Setup Gate | - | - | - |
| A-share Institutional Flow Tracker | - | - | - |
| A-share Global Signal | - | - | - |
| A-share Futures Crowding Detector | - | - | - |
| A-share ETF Options Assistant | - | - | - |
| A-share ETF Rotation Ranker | - | - | - |

「-」は不要を意味します。「必須」はそのプロバイダーなしでは実行できないこと、「推奨」は代替手段があるものの優先される経路であること、「任意」は機能強化にのみ使用することを意味します。
