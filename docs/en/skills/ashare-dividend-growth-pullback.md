---
layout: default
title: "Ashare Dividend Growth Pullback"
grand_parent: English
parent: Skill Guides
nav_order: 15
lang_peer: /ja/skills/ashare-dividend-growth-pullback/
permalink: /en/skills/ashare-dividend-growth-pullback/
generated: true
---

# Ashare Dividend Growth Pullback
{: .no_toc }

A股红利成长回调筛选：分红 2 年 CAGR ≥10%、股息率 ≥1.5%、RSI14 ≤45 的回调标的，输出成长/股息/回调三维评分与等级。Use when the user asks about 红利成长股、分红增长、回调买入股息股、div growth pullback.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-dividend-growth-pullback.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-dividend-growth-pullback){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股红利成长回调（ashare-dividend-growth-pullback）

---

## 2. When to Use

- 找"分红在成长、股价在回调"的红利股（区别于纯高股息的价值分红）
- 与 `ashare-dividend-screener` 搭配：前者偏成长性，后者偏静态股息率
- 闸门 CAUTION/HIGH 时的防守配置候选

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

- `skills/ashare-dividend-growth-pullback/references/methodology.md`

**Scripts:**

- `skills/ashare-dividend-growth-pullback/scripts/pullback_math.py`
- `skills/ashare-dividend-growth-pullback/scripts/screen_dividend_growth.py`
