---
layout: default
title: "Ashare Stockbee Signals"
grand_parent: English
parent: Skill Guides
nav_order: 37
lang_peer: /ja/skills/ashare-stockbee-signals/
permalink: /en/skills/ashare-stockbee-signals/
generated: true
---

# Ashare Stockbee Signals
{: .no_toc }

A股 Stockbee 信号筛选：动量爆发（4%突破/实体突破/区间扩张）+ 衰竭锤子（下穿回收+长下影反转），闸门感知。Use when the user asks about A股启动信号、动量爆发、衰竭锤子、Stockbee买点、当日突破信号.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/ashare-stockbee-signals.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/ashare-stockbee-signals){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

# A股 Stockbee 信号（ashare-stockbee-signals）

---

## 2. When to Use

- 寻找**当日启动**的顺势买点（动量爆发：4%突破/区间扩张/实体突破）
- 寻找**回调衰竭**的反转买点（衰竭锤子：下穿回收 + 长下影）
- 与市场闸门（ashare-market-gate）联动：SEVERE 降级、HIGH 警告

---

## 3. Prerequisites

- **API Key:** None required
- **Python 3.9+** recommended

---

## 4. Quick Start

1. 快照粗筛（非ST、3-300元、流通市值≥20亿、换手率≥0.5%），按换手率取前 400 只
2. 日线缓存逐只评估两种信号（评分 + A/B/C/D 评级）
3. 闸门感知：SEVERE → 全部信号降级"禁止开仓"；HIGH → 警告标记
4. 合并报告 `reports/ashare_stockbee_YYYYMMDD.md / .json`

---

## 5. Workflow

1. 快照粗筛（非ST、3-300元、流通市值≥20亿、换手率≥0.5%），按换手率取前 400 只
2. 日线缓存逐只评估两种信号（评分 + A/B/C/D 评级）
3. 闸门感知：SEVERE → 全部信号降级"禁止开仓"；HIGH → 警告标记
4. 合并报告 `reports/ashare_stockbee_YYYYMMDD.md / .json`

---

## 6. Resources

**References:**

- `skills/ashare-stockbee-signals/references/methodology.md`

**Scripts:**

- `skills/ashare-stockbee-signals/scripts/exhaustion_hammer.py`
- `skills/ashare-stockbee-signals/scripts/momentum_burst.py`
- `skills/ashare-stockbee-signals/scripts/screen_stockbee.py`
- `skills/ashare-stockbee-signals/scripts/stockbee_core.py`
