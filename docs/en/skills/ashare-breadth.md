---
layout: default
title: "Ashare Breadth"
grand_parent: English
parent: Skill Guides
nav_order: 11
lang_peer: /ja/skills/ashare-breadth/
permalink: /en/skills/ashare-breadth/
generated: true
---

# Ashare Breadth
{: .no_toc }

A股市场宽度看板：MA20/MA50/MA200 上方占比、涨跌家数、52 周新高新低，合成 0-100 宽度分（STRONG/NEUTRAL/WEAK/PANIC），并与市场闸门交叉检查。Use when the user asks about A股市场宽度、多少股票在均线上方、涨跌家数、新高新低.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-breadth.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-breadth){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股市场宽度看板（ashare-breadth）

---

## 2. When to Use

- 判断上涨/下跌的"内部质量"：指数涨了，但有多少股票在均线上方？
- 与市场闸门交叉验证：闸门 CAUTION 但宽度 STRONG（或反之）提示背离
- 复盘市场大底/大顶时的新高新低极端读数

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

- `skills/ashare-breadth/references/methodology.md`

**Scripts:**

- `skills/ashare-breadth/scripts/breadth_dashboard.py`
- `skills/ashare-breadth/scripts/breadth_math.py`
