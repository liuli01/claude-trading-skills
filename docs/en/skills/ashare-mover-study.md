---
layout: default
title: "Ashare Mover Study"
grand_parent: English
parent: Skill Guides
nav_order: 31
lang_peer: /ja/skills/ashare-mover-study/
permalink: /en/skills/ashare-mover-study/
generated: true
---

# Ashare Mover Study
{: .no_toc }

A股涨停研究：按板别（主板10%/创业板科创板20%/北交所30%）识别近 120 个交易日的涨停事件，统计次日跳空、次日收益、5 日最大与收盘涨幅，并按市值分层对比。Use when the user asks about 涨停复盘、涨停后走势、连板统计、mover study.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-mover-study.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-mover-study){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股涨停研究（ashare-mover-study）

---

## 2. When to Use

- 复盘涨停后次日/5日的平均表现（胜率、跳空、最大涨幅）
- 对比主板 10cm 与双创 20cm 的涨停后行为差异
- 为短线策略设定合理预期（涨停追高的历史胜率基线）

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

- `skills/ashare-mover-study/references/methodology.md`

**Scripts:**

- `skills/ashare-mover-study/scripts/mover_math.py`
- `skills/ashare-mover-study/scripts/study_movers.py`
