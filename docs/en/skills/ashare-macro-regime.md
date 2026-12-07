---
layout: default
title: "Ashare Macro Regime"
grand_parent: English
parent: Skill Guides
nav_order: 28
lang_peer: /ja/skills/ashare-macro-regime/
permalink: /en/skills/ashare-macro-regime/
generated: true
---

# Ashare Macro Regime
{: .no_toc }

A股宏观 Regime 检测：六因子投票（沪深300趋势、大小盘、成长价值、10Y国债利率、期限利差、量能），输出 RISK_ON/NEUTRAL/RISK_OFF 与风格建议。Use when the user asks about 宏观环境、risk on/off、风格切换、利率与股市、大小盘风格.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-macro-regime.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-macro-regime){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股宏观 Regime（ashare-macro-regime）

---

## 2. When to Use

- 判断当前宏观环境偏进攻还是偏防守（月/季度级别）
- 闸门（日线派发/FTD）之上的"大方向"参考
- 风格判断：该偏成长/小盘，还是红利/低波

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

- `skills/ashare-macro-regime/references/methodology.md`

**Scripts:**

- `skills/ashare-macro-regime/scripts/detect_macro_regime.py`
- `skills/ashare-macro-regime/scripts/macro_math.py`
