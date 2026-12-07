---
layout: default
title: "Ashare PEAD Lite"
grand_parent: English
parent: Skill Guides
nav_order: 35
lang_peer: /ja/skills/ashare-pead-lite/
permalink: /en/skills/ashare-pead-lite/
generated: true
---

# Ashare PEAD Lite
{: .no_toc }

A股 PEAD-lite 筛选：用业绩报表公告日定位事件，过滤正向反应日（1%-13%），跟踪 MONITORING/PULLBACK/BREAKOUT/EXPIRED 阶段并按盈利惊喜、反应强度、漂移质量与结构评分。Use when the user asks about 财报后漂移、PEAD、业绩超预期选股、公告后走势.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-pead-lite.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-pead-lite){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股 PEAD-lite（ashare-pead-lite）

---

## 2. When to Use

- 财报公告后寻找仍在漂移窗口（20 个交易日内）的强势股
- 区分「刚突破」（BREAKOUT，可考虑入场）与「已过期」（EXPIRED，仅记录）
- 与市场闸门联动：CAUTION/HIGH 时收紧对 BREAKOUT 的仓位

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

- `skills/ashare-pead-lite/references/methodology.md`

**Scripts:**

- `skills/ashare-pead-lite/scripts/pead_math.py`
- `skills/ashare-pead-lite/scripts/screen_pead.py`
