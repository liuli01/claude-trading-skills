---
layout: default
title: "Ashare Global Signal"
grand_parent: English
parent: Skill Guides
nav_order: 24
lang_peer: /ja/skills/ashare-global-signal/
permalink: /en/skills/ashare-global-signal/
generated: true
---

# Ashare Global Signal
{: .no_toc }

A股盘前外盘信号：美股隔夜（道指/标普/纳指）+ 日韩台早盘（日经225/首尔综合/台湾加权）涨跌与合成情绪 RISK_ON/SOFT_OFF/RISK_OFF/PANIC/SELL_BIAS/CAUTIOUS/NEUTRAL，作为 A股开盘前的背景板。Use when the user asks about 外盘、日韩、美股、隔夜、盘前、外围、亚太、全球市场对A股影响.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-global-signal.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-global-signal){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股盘前外盘信号（ashare-global-signal）

---

## 2. When to Use

- 盘前想快速了解"昨晚美股、今早日韩"对 A股开盘的指向
- 判断外围是 RISK_ON 还是 RISK_OFF、是否恐慌性补跌
- 叠加市场闸门：外盘只是背景，开仓决策仍看 A股自身闸门/FTD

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

- `skills/ashare-global-signal/references/methodology.md`

**Scripts:**

- `skills/ashare-global-signal/scripts/global_math.py`
- `skills/ashare-global-signal/scripts/global_signal.py`
