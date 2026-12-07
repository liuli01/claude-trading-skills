---
layout: default
title: "Ashare Institutional Flow"
grand_parent: English
parent: Skill Guides
nav_order: 25
lang_peer: /ja/skills/ashare-institutional-flow/
permalink: /en/skills/ashare-institutional-flow/
generated: true
---

# Ashare Institutional Flow
{: .no_toc }

A股机构流向：近N天龙虎榜机构净买额占比 + 最新季度机构持股比例变化 + 股东户数变化，加权评分 STRONG/NEUTRAL/WEAK，识别机构吸筹标的。Use when the user asks about 机构资金、龙虎榜、机构持股、筹码集中、主力吸筹.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-institutional-flow.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-institutional-flow){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股机构流向（ashare-institutional-flow）

---

## 2. When to Use

- 找机构席位连续净买入、且基金/机构季度增持、户数同步下降的标的
- 与 `ashare-news-reaction-failure` 的逆向信号交叉（机构吸筹 vs 利好不涨）
- 财报季/季度调仓后的机构动向复盘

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

- `skills/ashare-institutional-flow/references/methodology.md`

**Scripts:**

- `skills/ashare-institutional-flow/scripts/detect_institutional_flow.py`
- `skills/ashare-institutional-flow/scripts/flow_math.py`
