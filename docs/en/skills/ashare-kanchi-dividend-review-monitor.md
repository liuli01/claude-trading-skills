---
layout: default
title: "Ashare Kanchi Dividend Review Monitor"
grand_parent: English
parent: Skill Guides
nav_order: 26
lang_peer: /ja/skills/ashare-kanchi-dividend-review-monitor/
permalink: /en/skills/ashare-kanchi-dividend-review-monitor/
generated: true
---

# Ashare Kanchi Dividend Review Monitor
{: .no_toc }

A股 Kanchi 红利复盘监控：对持仓或 SOP 候选执行 T1 砍息/T2 股息率过低/T3 质量恶化/T4 破位/T5 披露缺失 五项触发检查，输出 OK/WARN/REVIEW 队列。Use when the user asks about 红利股复盘、持仓检查、分红风险监控、kanchi review.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-kanchi-dividend-review-monitor.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-kanchi-dividend-review-monitor){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股 Kanchi 红利复盘监控（ashare-kanchi-dividend-review-monitor）

---

## 2. When to Use

- 每周/每月对红利持仓做一次机械检查（避免只看价格）
- Kanchi SOP 给出 PASS/WAIT_ENTRY 后，持续跟踪触发条件
- 财报季/分红季的异常筛查（砍息、利润转亏）

---

## 3. Prerequisites

- **API Key:** None required
- **Python 3.9+** recommended

---

## 4. Quick Start

Invoke this skill by describing your analysis needs to Claude.

---

## 5. Workflow

See the skill's SKILL.md for the complete workflow.

---

## 6. Resources

**References:**

- `skills/ashare-kanchi-dividend-review-monitor/references/methodology.md`

**Scripts:**

- `skills/ashare-kanchi-dividend-review-monitor/scripts/review_holdings.py`
- `skills/ashare-kanchi-dividend-review-monitor/scripts/review_math.py`
