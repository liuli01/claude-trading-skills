---
layout: default
title: "Ashare Pair Trade"
grand_parent: English
parent: Skill Guides
nav_order: 34
lang_peer: /ja/skills/ashare-pair-trade/
permalink: /en/skills/ashare-pair-trade/
generated: true
---

# Ashare Pair Trade
{: .no_toc }

A股配对交易筛选：本地日线两两检验对数价格相关性（默认≥0.7）、协整（简化 ADF）、价差 z 分与半衰期，输出可交易配对与 LONG/SHORT_SPREAD 信号；支持单对深度分析。Use when the user asks about A股配对交易、统计套利、价差回归、协整选对.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-pair-trade.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-pair-trade){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股配对交易（ashare-pair-trade）

---

## 2. When to Use

- 找统计套利候选：高相关 + 协整 + 半衰期适中（0.5–60 个交易日）
- 单对深度分析：已有候选对时看 β、价差 z 分与信号
- 闸门 CAUTION 时的中性策略补充（配对交易不依赖单边方向）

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

- `skills/ashare-pair-trade/references/methodology.md`

**Scripts:**

- `skills/ashare-pair-trade/scripts/find_pairs.py`
- `skills/ashare-pair-trade/scripts/pair_math.py`
