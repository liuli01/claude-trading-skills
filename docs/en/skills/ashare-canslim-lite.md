---
layout: default
title: "Ashare CANSLIM Lite"
grand_parent: English
parent: Skill Guides
nav_order: 13
lang_peer: /ja/skills/ashare-canslim-lite/
permalink: /en/skills/ashare-canslim-lite/
generated: true
---

# Ashare CANSLIM Lite
{: .no_toc }

A股 CANSLIM-lite 选股：akshare 业绩报表做 C（当季盈利）/A（年度盈利）/N（距52周高）/S（换手）/L（相对强度）五维评分，M 维度直接对接市场闸门并强制降档；I（机构）无免费数据不计分。Use when the user asks about A股成长股选股、CANSLIM、业绩增长筛选、相对强度选股.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-canslim-lite.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-canslim-lite){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股 CANSLIM-lite 选股（ashare-canslim-lite）

---

## 2. When to Use

- 找"业绩加速 + 相对强度领先"的成长股候选
- 闸门 NORMAL/CAUTION 时产出候选池；HIGH/SEVERE 时等级强制降档提醒谨慎
- 按行业对比候选的盈利增速与 ROE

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

- `skills/ashare-canslim-lite/references/methodology.md`

**Scripts:**

- `skills/ashare-canslim-lite/scripts/canslim_score.py`
- `skills/ashare-canslim-lite/scripts/screen_canslim.py`
