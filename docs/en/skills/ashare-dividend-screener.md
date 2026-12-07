---
layout: default
title: "Ashare Dividend Screener"
grand_parent: English
parent: Skill Guides
nav_order: 16
lang_peer: /ja/skills/ashare-dividend-screener/
permalink: /en/skills/ashare-dividend-screener/
generated: true
---

# Ashare Dividend Screener
{: .no_toc }

A股分红筛选器：akshare 分红明细聚合年度每股分红，筛选连续多年分红（默认≥3年）且股息率达标（默认≥2%）的标的，A/B/C 分级并附带市场闸门状态。Use when the user asks about A股分红股、高股息选股、股息率筛选、连续分红标的.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-dividend-screener.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-dividend-screener){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股分红筛选器（ashare-dividend-screener）

---

## 2. When to Use

- 构建高股息防守组合（配合市场闸门 HIGH/SEVERE 时的降仓信号）
- 验证个股分红持续性：连续年数、是否缩水、股息率是否达标
- 对比候选的股息率/连续分红年数/增长率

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

- `skills/ashare-dividend-screener/references/methodology.md`

**Scripts:**

- `skills/ashare-dividend-screener/scripts/dividend_analyzer.py`
- `skills/ashare-dividend-screener/scripts/screen_dividends.py`
