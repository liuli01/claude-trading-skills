---
layout: default
title: "Ashare Earnings Calendar"
grand_parent: English
parent: Skill Guides
nav_order: 18
lang_peer: /ja/skills/ashare-earnings-calendar/
permalink: /en/skills/ashare-earnings-calendar/
generated: true
---

# Ashare Earnings Calendar
{: .no_toc }

A股财报日历：巨潮披露日历给出逐只预约/变更/实际披露日期，按窗口列出披露日程；一季报/三季报按法定截止日提示。Use when the user asks about A股财报日历、什么时候出业绩、预约披露日期.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-earnings-calendar.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-earnings-calendar){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股财报日历（ashare-earnings-calendar）

---

## 2. When to Use

- 查某只股票或某行业什么时候披露财报
- 财报季前规划：哪些股票集中在同一周披露
- 判断"这一期是否已开始预约"（次年 1 月前通常查不到）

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

- `skills/ashare-earnings-calendar/references/methodology.md`

**Scripts:**

- `skills/ashare-earnings-calendar/scripts/calendar_math.py`
- `skills/ashare-earnings-calendar/scripts/earnings_calendar.py`
