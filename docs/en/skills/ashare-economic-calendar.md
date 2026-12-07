---
layout: default
title: "Ashare Economic Calendar"
grand_parent: English
parent: Skill Guides
nav_order: 20
lang_peer: /ja/skills/ashare-economic-calendar/
permalink: /en/skills/ashare-economic-calendar/
generated: true
---

# Ashare Economic Calendar
{: .no_toc }

A股宏观日历：按惯例排期生成 PMI、CPI/PPI、进出口、金融数据、经济数据、LPR、GDP 的未来发布时间（遇周末顺延），可选附带最新已公布值。Use when the user asks about 宏观日历、数据发布时间、PMI/CPI/LPR 什么时候公布.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-economic-calendar.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-economic-calendar){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股宏观日历（ashare-economic-calendar）

---

## 2. When to Use

- 规划宏观事件周的仓位（PMI/CPI/金融数据/LPR 前后）
- 查某个指标下一次公布的惯例日期
- 对照最新已公布值（PMI、CPI 同比、LPR、M2）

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

- `skills/ashare-economic-calendar/references/methodology.md`

**Scripts:**

- `skills/ashare-economic-calendar/scripts/ashare_economic_calendar.py`
- `skills/ashare-economic-calendar/scripts/econ_math.py`
