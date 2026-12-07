---
layout: default
title: "Ashare Downtrend Duration"
grand_parent: English
parent: Skill Guides
nav_order: 17
lang_peer: /ja/skills/ashare-downtrend-duration/
permalink: /en/skills/ashare-downtrend-duration/
generated: true
---

# Ashare Downtrend Duration
{: .no_toc }

A股下跌时长分析：滚动窗口峰谷检测识别回调段（深度≥5%、持续≥3交易日），统计时长分布并按市值分层，输出 HTML 直方图。Use when the user asks about A股回调时长、下跌持续多久、峰谷分析、调整周期统计.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-downtrend-duration.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-downtrend-duration){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股下跌时长分析（ashare-downtrend-duration）

---

## 2. When to Use

- 评估当前回调在历史上的时长分位（P25/P50/P75/P90）
- 对比大/中/小市值股票的回调时长差异（A股实测：大盘股回调更短）
- 为衰竭锤子等反转买点提供"回调是否够久"的参考坐标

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

- `skills/ashare-downtrend-duration/references/methodology.md`

**Scripts:**

- `skills/ashare-downtrend-duration/scripts/analyze_downtrends.py`
- `skills/ashare-downtrend-duration/scripts/run_downtrend_duration.py`
