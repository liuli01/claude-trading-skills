---
layout: default
title: "Ashare Market Gate"
grand_parent: English
parent: Skill Guides
nav_order: 29
lang_peer: /ja/skills/ashare-market-gate/
permalink: /en/skills/ashare-market-gate/
generated: true
---

# Ashare Market Gate
{: .no_toc }

A股市场总闸门：IBD 派发日监控 + 欧奈尔 FTD 跟进日检测，回答"现在能不能做"。跟踪上证指数/创业板指/科创50，输出 NORMAL/CAUTION/HIGH/SEVERE 闸门等级与新仓上限建议。Use when the user asks about A股大盘环境、市场总闸门、派发日、FTD跟进日、现在能不能开仓、市场风险等级.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-market-gate.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-market-gate){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股市场总闸门（ashare-market-gate）

---

## 2. When to Use

- 开仓前判断市场环境总闸门（"现在能不能做"）
- 每日收盘后更新闸门状态，供动量筛选器/盯盘哨兵消费
- 监测底部反转信号（FTD 跟进日）与顶部风险累积（派发日聚集）

---

## 3. Prerequisites

- **API Key:** None required
- **Python 3.9+** recommended

---

## 4. Quick Start

1. 拉取三指数日线（`data/ashare/index_bars/` 缓存，同日复用）
2. 每指数：派发日检测（跌≥0.2%放量，25日过期，反弹5%失效）→ d5/d15/d25 计数 → 风险分级
3. 每指数：FTD 状态机（回调≥3%+3连阴 → Day1 → 第4-10天放量大涨确认 → 失效/恢复跟踪）
4. 三指数合成总闸门等级 → 新仓上限（100/60/30/0%）
5. 输出中文报告 + 状态文件 `data/ashare/market_gate.json`

---

## 5. Workflow

1. 拉取三指数日线（`data/ashare/index_bars/` 缓存，同日复用）
2. 每指数：派发日检测（跌≥0.2%放量，25日过期，反弹5%失效）→ d5/d15/d25 计数 → 风险分级
3. 每指数：FTD 状态机（回调≥3%+3连阴 → Day1 → 第4-10天放量大涨确认 → 失效/恢复跟踪）
4. 三指数合成总闸门等级 → 新仓上限（100/60/30/0%）
5. 输出中文报告 + 状态文件 `data/ashare/market_gate.json`

---

## 6. Resources

**References:**

- `skills/ashare-market-gate/references/methodology.md`

**Scripts:**

- `skills/ashare-market-gate/scripts/data_loader.py`
- `skills/ashare-market-gate/scripts/distribution_day_tracker.py`
- `skills/ashare-market-gate/scripts/ftd_tracker.py`
- `skills/ashare-market-gate/scripts/gate_combiner.py`
- `skills/ashare-market-gate/scripts/market_gate.py`
- `skills/ashare-market-gate/scripts/models.py`
- `skills/ashare-market-gate/scripts/report_generator.py`
- `skills/ashare-market-gate/scripts/risk_classifier.py`
