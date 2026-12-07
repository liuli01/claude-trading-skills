---
layout: default
title: "Ashare Episodic Pivot"
grand_parent: English
parent: Skill Guides
nav_order: 21
lang_peer: /ja/skills/ashare-episodic-pivot/
permalink: /en/skills/ashare-episodic-pivot/
generated: true
---

# Ashare Episodic Pivot
{: .no_toc }

A股事件驱动突破（Episodic Pivot）：扫描近几个交易日的跳空≥3%、涨幅≥4%、量比≥2.5、事件前 20 日区间≤20% 的突破日，五因子评分 A/B/C 分级。Use when the user asks about 事件驱动突破、Episodic Pivot、跳空放量突破、突发事件行情.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-episodic-pivot.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-episodic-pivot){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股事件驱动突破（ashare-episodic-pivot）

---

## 2. When to Use

- 捕捉"底部横盘后跳空放量"的事件驱动突破日
- 与 Stockbee 动量爆发互补：EP 强调"事件 + 突破 + 之前有底座"
- 闸门 NORMAL/CAUTION 时作为短线观察池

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

- `skills/ashare-episodic-pivot/references/methodology.md`

**Scripts:**

- `skills/ashare-episodic-pivot/scripts/episodic_pivot.py`
- `skills/ashare-episodic-pivot/scripts/screen_episodic_pivots.py`
