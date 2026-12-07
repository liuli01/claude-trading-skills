---
layout: default
title: "Ashare Position Sizer"
grand_parent: English
parent: Skill Guides
nav_order: 36
lang_peer: /ja/skills/ashare-position-sizer/
permalink: /en/skills/ashare-position-sizer/
generated: true
---

# Ashare Position Sizer
{: .no_toc }

A股仓位计算器：按风险预算算整手股数、仓位上限截断、涨跌停价与交易成本（佣金/印花税/过户费）。Use when the user asks about A股仓位、买多少股、止损仓位、涨跌停价、交易成本.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-position-sizer.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-position-sizer){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股仓位计算器（ashare-position-sizer）

---

## 2. When to Use

- 给定入场价/止损价，算该买多少股（含整手向下取整）
- 检查计划是否超过仓位上限
- 估算买入/卖出成本与税费
- 核对涨跌停价（10/20/30cm 板）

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

- `skills/ashare-position-sizer/references/methodology.md`

**Scripts:**

- `skills/ashare-position-sizer/scripts/position_sizer.py`
