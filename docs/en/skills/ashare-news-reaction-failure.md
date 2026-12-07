---
layout: default
title: "Ashare News Reaction Failure"
grand_parent: English
parent: Skill Guides
nav_order: 32
lang_peer: /ja/skills/ashare-news-reaction-failure/
permalink: /en/skills/ashare-news-reaction-failure/
generated: true
---

# Ashare News Reaction Failure
{: .no_toc }

A股「利好不涨」检测：以业绩公告（净利同比≥门槛）为事件，用事件前 60 日涨幅作拥挤度代理，识别公告后跑输基准的利好不涨信号并评分 A/B/C。Use when the user asks about 利好不涨、逆向信号、news reaction failure、拥挤交易.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-news-reaction-failure.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-news-reaction-failure){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股「利好不涨」检测（ashare-news-reaction-failure）

---

## 2. When to Use

- 找"股价已大涨、利好落地却不涨反跌"的标的（情绪见顶的早期信号）
- 与 `ashare-earnings-reaction` 互补：一个看反应强度，一个看反应失败
- 输出供 `ashare-contrarian-gate` 做价格行为确认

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

- `skills/ashare-news-reaction-failure/references/methodology.md`

**Scripts:**

- `skills/ashare-news-reaction-failure/scripts/detect_news_failure.py`
- `skills/ashare-news-reaction-failure/scripts/failure_math.py`
