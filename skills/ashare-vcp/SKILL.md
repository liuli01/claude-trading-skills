---
name: ashare-vcp
description: A股 VCP 筛选：Minervini 趋势模板（价格>MA50>MA150>MA200、MA200上行、距52周高≤25%、RS≥70）+ 波动收缩形态（回撤逐次收窄、量能枯竭），输出买点与分级。Use when the user asks about A股 VCP、波动收缩、杯柄/平台整理、Minervini 选股.
---

# A股 VCP 筛选（ashare-vcp）

移植自美股技能 `vcp-screener`。美股版扫描 S&P 500；A股版扫描本地流动性池
（快照按成交额取前 N 只），趋势模板与收缩形态规则保持 Minervini 原义。

## When to Use

- 找处于波动收缩末段、接近买点的强势股
- 复盘"趋势没问题但收缩不成立"的近失名单（报告单独一节）
- 与市场闸门联动：CAUTION 时优先 BREAKOUT 概率高的 A 级形态

## Script Usage

```bash
# 在线：按成交额取前 300 只，趋势模板 + VCP 检测
python3 skills/ashare-vcp/scripts/screen_vcp.py --output-dir reports/

# 只看高分 / 扩大样本
python3 skills/ashare-vcp/scripts/screen_vcp.py --min-total 70 --max-candidates 500

# 离线 fixture
python3 skills/ashare-vcp/scripts/screen_vcp.py --fixture-dir <dir> --output-dir <dir>
```

## Method

1. **趋势模板**：收盘 > MA50 > MA150 > MA200、MA200 上行、距 52 周高 ≤25%、
   高于 52 周低 ≥30%、相对强度分位（对沪深300，120 日）≥70。
2. **VCP**：只看最近 80 根日线内的摆动点，取最后 3 段收缩；
   回撤深度逐次收窄 + 末段均量 ≤ 首段 ×0.7（量能枯竭）。
3. **评分**（0-100）：趋势 30 + 收缩段数 20 + 收窄 15 + 量枯 15 + 末次紧致度 10 + 距买点 10。
   等级：A ≥70；B ≥55；C <55。
4. 买点 = 最近一段收缩的高点；报告列出距买点百分比。

## Output

`reports/ashare_vcp_YYYYMMDD.md / .json`：合格候选表 + 近失表（趋势通过但未收窄）
+ 趋势模板未通过原因；头部含闸门状态。

## Resources

- `references/methodology.md` — 趋势模板与收缩定义、窗口选择依据与局限
