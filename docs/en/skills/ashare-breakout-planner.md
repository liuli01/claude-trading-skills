---
layout: default
title: "Ashare Breakout Planner"
grand_parent: English
parent: Skill Guides
nav_order: 12
lang_peer: /ja/skills/ashare-breakout-planner/
permalink: /en/skills/ashare-breakout-planner/
generated: true
---

# Ashare Breakout Planner
{: .no_toc }

A股突破交易计划：读取 VCP 报告，生成买点、止损、2R/3R 目标、整手股数与仓位上限（含 T+1 与闸门限仓）。Use when the user asks about 突破买入计划、VCP 买点、止损位、仓位计算.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-breakout-planner.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-breakout-planner){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股突破交易计划（ashare-breakout-planner）

---

## 2. When to Use

- VCP 筛选出候选后，把形态转成可执行的买入计划
- 按闸门仓位上限自动收缩计划
- 复盘时核对计划价与止损宽度

---

## 3. Prerequisites

先运行 `ashare-vcp` 生成 `reports/ashare_vcp_*.json`。
建议先运行 `ashare-global-signal` 生成 `reports/ashare_global_signal_*.json`——
计划会按外盘合成状态标注可执行性：**只在 RISK_ON 日执行买入**（回测验证：
RISK_ON +0.43R～+0.57R，其余状态为负），其余状态计划仅供观望。

---

## 4. Quick Start

Invoke this skill by describing your analysis needs to Claude.

---

## 5. Workflow

See the skill's SKILL.md for the complete workflow.

---

## 6. Resources

**References:**

- `skills/ashare-breakout-planner/references/methodology.md`

**Scripts:**

- `skills/ashare-breakout-planner/scripts/breakout_plan.py`
- `skills/ashare-breakout-planner/scripts/plan_breakouts.py`
