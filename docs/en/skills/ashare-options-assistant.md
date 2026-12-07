---
layout: default
title: "Ashare Options Assistant"
grand_parent: English
parent: Skill Guides
nav_order: 33
lang_peer: /ja/skills/ashare-options-assistant/
permalink: /en/skills/ashare-options-assistant/
generated: true
---

# Ashare Options Assistant
{: .no_toc }

A股 ETF 期权助手（简化版）：QVIX 隐含波动率分位/regime + 50ETF 期权链 ATM 跨式成本与盈亏平衡（按 put-call parity 识别 ATM，不依赖标的现价）。Use when the user asks about 期权波动率、QVIX、跨式策略、ETF期权、隐含波动率.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-options-assistant.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-options-assistant){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股 ETF 期权助手（ashare-options-assistant）

---

## 2. When to Use

- 判断当前期权隐含波动率处于历史什么位置（低波/正常/高波/极端）
- 计算 50ETF 期权 ATM 跨式的成本、盈亏平衡与最大亏损
- 与 `ashare-futures-crowding` 交叉：QVIX 极端 + 期货深贴水 → 指数级恐慌拥挤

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

- `skills/ashare-options-assistant/references/methodology.md`

**Scripts:**

- `skills/ashare-options-assistant/scripts/options_assistant.py`
- `skills/ashare-options-assistant/scripts/options_math.py`
