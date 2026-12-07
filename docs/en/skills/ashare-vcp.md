---
layout: default
title: "Ashare VCP"
grand_parent: English
parent: Skill Guides
nav_order: 39
lang_peer: /ja/skills/ashare-vcp/
permalink: /en/skills/ashare-vcp/
generated: true
---

# Ashare VCP
{: .no_toc }

A股 VCP 筛选：Minervini 趋势模板（价格>MA50>MA150>MA200、MA200上行、距52周高≤25%、RS≥70）+ 波动收缩形态（回撤逐次收窄、量能枯竭），输出买点与分级。Use when the user asks about A股 VCP、波动收缩、杯柄/平台整理、Minervini 选股.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-vcp.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-vcp){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股 VCP 筛选（ashare-vcp）

---

## 2. When to Use

- 找处于波动收缩末段、接近买点的强势股
- 复盘"趋势没问题但收缩不成立"的近失名单（报告单独一节）
- 与市场闸门联动：CAUTION 时优先 BREAKOUT 概率高的 A 级形态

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

- `skills/ashare-vcp/references/methodology.md`

**Scripts:**

- `skills/ashare-vcp/scripts/screen_vcp.py`
- `skills/ashare-vcp/scripts/vcp_math.py`
