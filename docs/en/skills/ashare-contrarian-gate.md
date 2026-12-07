---
layout: default
title: "Ashare Contrarian Gate"
grand_parent: English
parent: Skill Guides
nav_order: 14
lang_peer: /ja/skills/ashare-contrarian-gate/
permalink: /en/skills/ashare-contrarian-gate/
generated: true
---

# Ashare Contrarian Gate
{: .no_toc }

A股逆向闸门：消费「利好不涨」报告，用事件后价格行为（跌破MA20且MA20下行/事件后新高）合成 READY/WATCH/REJECT 逆向布局状态。Use when the user asks about 逆向布局、利好不涨确认、contrarian setup、情绪顶确认.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-contrarian-gate.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-contrarian-gate){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股逆向闸门（ashare-contrarian-gate）

---

## 2. When to Use

- 把"利好不涨"信号转成可执行的状态（只观察、等待确认、放弃）
- 逆向布局前的最后一道检查：市场是否真的开始定价下行
- 与闸门联动：市场 CAUTION 时逆向信号更值得跟踪

---

## 3. Prerequisites

先运行 `ashare-news-reaction-failure` 生成
`reports/ashare_news_failure_*.json`。

---

## 4. Quick Start

Invoke this skill by describing your analysis needs to Claude.

---

## 5. Workflow

See the skill's SKILL.md for the complete workflow.

---

## 6. Resources

**References:**

- `skills/ashare-contrarian-gate/references/methodology.md`

**Scripts:**

- `skills/ashare-contrarian-gate/scripts/build_contrarian_gate.py`
- `skills/ashare-contrarian-gate/scripts/gate_math.py`
