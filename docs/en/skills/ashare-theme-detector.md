---
layout: default
title: "Ashare Theme Detector"
grand_parent: English
parent: Skill Guides
nav_order: 38
lang_peer: /ja/skills/ashare-theme-detector/
permalink: /en/skills/ashare-theme-detector/
generated: true
---

# Ashare Theme Detector
{: .no_toc }

A股主题检测器：用自维护主题成分表 + 本地日线计算各主题 20/60 日收益中位数与 MA50 宽度，跨主题 z 分排名并输出 LEADING/EMERGING/FADING/WEAK 信号与领涨股。Use when the user asks about A股板块轮动、主题强弱、题材热度、板块排名.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-theme-detector.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-theme-detector){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股主题检测器（ashare-theme-detector）

---

## 2. When to Use

- 判断当前哪些主题在领涨（LEADING）、哪些窄基领涨（EMERGING）、哪些在退潮（FADING/WEAK）
- 主题内挑领涨股作为个股研究入口
- 与市场闸门联动：CAUTION/HIGH 时优先看 LEADING 主题的缩量回调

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

- `skills/ashare-theme-detector/references/methodology.md`
- `skills/ashare-theme-detector/references/themes.yaml`

**Scripts:**

- `skills/ashare-theme-detector/scripts/detect_themes.py`
- `skills/ashare-theme-detector/scripts/theme_math.py`
