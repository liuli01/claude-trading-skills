---
layout: default
title: "Ashare ETF Rotation"
grand_parent: English
parent: Skill Guides
nav_order: 22
lang_peer: /ja/skills/ashare-etf-rotation/
permalink: /en/skills/ashare-etf-rotation/
generated: true
---

# Ashare ETF Rotation
{: .no_toc }

A股 ETF 轮动排名：23 只宽基/行业/风格/债券/黄金/跨境 ETF 的 20/60/120 日收益、60 日超额、MA 趋势与回撤，输出 LEADING/EMERGING/FADING/WEAK 与攻防轮动 RISK_ON/RISK_OFF。Use when the user asks about ETF 选择、ETF 轮动、行业 ETF 强弱、不选股买什么、宽基ETF.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-etf-rotation.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-etf-rotation){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股 ETF 轮动排名（ashare-etf-rotation）

---

## 2. When to Use

- "不选股买什么"：在宽基/行业/风格/债券/黄金/跨境之间选方向
- 判断当前是进攻（成长/科技）还是防御（银行/红利/债券/黄金）占优
- 与闸门联动：SEVERE 时只看债券/黄金 ETF，NORMAL 时看 LEADING 宽基/行业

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

- `skills/ashare-etf-rotation/references/methodology.md`

**Scripts:**

- `skills/ashare-etf-rotation/scripts/etf_math.py`
- `skills/ashare-etf-rotation/scripts/rank_etfs.py`
