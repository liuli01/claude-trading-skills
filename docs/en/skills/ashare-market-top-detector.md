---
layout: default
title: "Ashare Market Top Detector"
grand_parent: English
parent: Skill Guides
nav_order: 30
lang_peer: /ja/skills/ashare-market-top-detector/
permalink: /en/skills/ashare-market-top-detector/
generated: true
---

# Ashare Market Top Detector
{: .no_toc }

A股市场顶部风险检测：合成闸门 level、市场宽度、风格轮动与有效派发日数，输出 LOW/MEDIUM/HIGH/EXTREME 顶部风险与仓位建议。Use when the user asks about 市场顶部、见顶风险、要不要减仓、大盘风险.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-market-top-detector.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-market-top-detector){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股市场顶部风险检测（ashare-market-top-detector）

---

## 2. When to Use

- 回答"现在是不是该减仓/离场"
- 闸门与宽度、轮动交叉验证后的总风险判断
- 周度复盘时的仓位纪律检查

---

## 3. Prerequisites

先生成输入（缺省读取最新文件）：
- `data/ashare/market_gate.json`（ashare-market-gate）
- `reports/ashare_breadth_*.json`（ashare-breadth）
- `reports/ashare_themes_*.json`（ashare-theme-detector）

---

## 4. Quick Start

Invoke this skill by describing your analysis needs to Claude.

---

## 5. Workflow

See the skill's SKILL.md for the complete workflow.

---

## 6. Resources

**References:**

- `skills/ashare-market-top-detector/references/methodology.md`

**Scripts:**

- `skills/ashare-market-top-detector/scripts/detect_market_top.py`
- `skills/ashare-market-top-detector/scripts/top_risk.py`
