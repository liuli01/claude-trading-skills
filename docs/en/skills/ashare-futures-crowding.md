---
layout: default
title: "Ashare Futures Crowding"
grand_parent: English
parent: Skill Guides
nav_order: 23
lang_peer: /ja/skills/ashare-futures-crowding/
permalink: /en/skills/ashare-futures-crowding/
generated: true
---

# Ashare Futures Crowding
{: .no_toc }

A股股指期货拥挤度（COT替代）：IF/IC/IH/IM 持仓量250日分位 + 基差 + QVIX分位，输出 EXTREME_FEAR/CROWDED_SHORT/CROWDED_LONG/NEUTRAL 指数级逆向信号。Use when the user asks about 股指期货持仓、基差、贴水升水、拥挤交易、COT替代.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-futures-crowding.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-futures-crowding){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股股指期货拥挤度（ashare-futures-crowding）

---

## 2. When to Use

- 判断指数级别的多空拥挤（大幅贴水 + 高持仓 = 空头拥挤）
- 与个股级逆向（news-reaction-failure）互补：一个看指数、一个看个股
- 极端恐慌时（QVIX 分位 ≥90 且深贴水）寻找指数级逆向做多窗口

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

- `skills/ashare-futures-crowding/references/methodology.md`

**Scripts:**

- `skills/ashare-futures-crowding/scripts/crowding_math.py`
- `skills/ashare-futures-crowding/scripts/detect_futures_crowding.py`
