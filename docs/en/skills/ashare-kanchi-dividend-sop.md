---
layout: default
title: "Ashare Kanchi Dividend SOP"
grand_parent: English
parent: Skill Guides
nav_order: 27
lang_peer: /ja/skills/ashare-kanchi-dividend-sop/
permalink: /en/skills/ashare-kanchi-dividend-sop/
generated: true
---

# Ashare Kanchi Dividend SOP
{: .no_toc }

A股 Kanchi 红利 SOP：五步评分（股息率门槛/连续分红/质量/估值/回调买点），输出 PASS/WAIT_ENTRY/REVIEW/REJECT 档位与买点价，可直接消费分红筛选器输出。Use when the user asks about かんち式配当投資、红利股深度筛选、股息投资 SOP、红利买点.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-kanchi-dividend-sop.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-kanchi-dividend-sop){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股 Kanchi 红利 SOP（ashare-kanchi-dividend-sop）

---

## 2. When to Use

- 对分红筛选器结果做深度"可买/等待/复核/淘汰"分级
- 计算回调买点（历史平均股息率 + alpha 反推）
- 为复盘监控（ashare-kanchi-dividend-review-monitor）准备初始持仓清单

---

## 3. Prerequisites

建议先运行 `ashare-dividend-screener` 生成候选：
`reports/ashare_dividend_*.json`（candidates[] 含 code/name/price）。

---

## 4. Quick Start

Invoke this skill by describing your analysis needs to Claude.

---

## 5. Workflow

See the skill's SKILL.md for the complete workflow.

---

## 6. Resources

**References:**

- `skills/ashare-kanchi-dividend-sop/references/methodology.md`

**Scripts:**

- `skills/ashare-kanchi-dividend-sop/scripts/build_sop_plan.py`
- `skills/ashare-kanchi-dividend-sop/scripts/kanchi_math.py`
