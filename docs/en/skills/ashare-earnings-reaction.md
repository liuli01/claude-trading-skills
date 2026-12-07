---
layout: default
title: "Ashare Earnings Reaction"
grand_parent: English
parent: Skill Guides
nav_order: 19
lang_peer: /ja/skills/ashare-earnings-reaction/
permalink: /en/skills/ashare-earnings-reaction/
generated: true
---

# Ashare Earnings Reaction
{: .no_toc }

A股财报后反应分析：用业绩报表公告日定位事件，按跳空 25%、财报前趋势 30%、量能放大 20%、MA200 15%、MA50 10% 五因子评分，A/B/C/D 分级。Use when the user asks about 财报后跳空、业绩超预期反应、财报行情、earnings reaction.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-earnings-reaction.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-earnings-reaction){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股财报后反应分析（ashare-earnings-reaction）

---

## 2. When to Use

- 财报季筛选「跳空高开 + 趋势向上 + 放量」的强势反应股
- 对比候选的跳空幅度、财报前趋势与量能
- 与 PEAD-lite 配合：反应强（本技能 A/B 级）→ 看是否进入漂移阶段（PEAD BREAKOUT）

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

- `skills/ashare-earnings-reaction/references/methodology.md`

**Scripts:**

- `skills/ashare-earnings-reaction/scripts/analyze_earnings_reactions.py`
- `skills/ashare-earnings-reaction/scripts/earnings_reaction.py`
