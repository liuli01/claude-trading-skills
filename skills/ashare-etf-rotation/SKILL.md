---
name: ashare-etf-rotation
description: A股 ETF 轮动排名：23 只宽基/行业/风格/债券/黄金/跨境 ETF 的 20/60/120 日收益、60 日超额、MA 趋势与回撤，输出 LEADING/EMERGING/FADING/WEAK 与攻防轮动 RISK_ON/RISK_OFF。Use when the user asks about ETF 选择、ETF 轮动、行业 ETF 强弱、不选股买什么、宽基ETF.
---

# A股 ETF 轮动排名（ashare-etf-rotation）

当个股不好选时，用 ETF 表达方向和风格。本技能对精选 ETF 池做统一的强弱排名与
攻防轮动判断，全部使用免费数据（腾讯快照 + 新浪日线）。

## When to Use

- "不选股买什么"：在宽基/行业/风格/债券/黄金/跨境之间选方向
- 判断当前是进攻（成长/科技）还是防御（银行/红利/债券/黄金）占优
- 与闸门联动：SEVERE 时只看债券/黄金 ETF，NORMAL 时看 LEADING 宽基/行业

## Script Usage

```bash
python3 skills/ashare-etf-rotation/scripts/rank_etfs.py --output-dir reports/

# 只看指定 ETF（会自动带上基准 510300）
python3 skills/ashare-etf-rotation/scripts/rank_etfs.py --codes 510300 159915 512800

# 离线 fixture（bars/<code>.csv：date,close）
python3 skills/ashare-etf-rotation/scripts/rank_etfs.py \
  --fixture-dir <dir> --output-dir <dir>
```

## Pool（23 只）

宽基：510300/510050/510500/512100/159915/588000；行业：银行/酒/医药/半导体/
新能源车/光伏/军工/证券/房地产/煤炭；风格：红利/红利低波；债券 511010；黄金 518880；
跨境：纳指/恒生科技/中概互联。每只带 `bucket`（offensive/defensive/neutral）。

## Signals

| 信号 | 条件 |
|---|---|
| LEADING | 20 日>0 **且 60 日>0**，且站上 MA20/MA50 |
| EMERGING | 20 日>0 但 60 日≤0 或未站上 MA50（反弹/窄基） |
| FADING | 20 日≤0 但 60 日>0 |
| WEAK | 其余 |

攻防轮动：进攻桶与防御桶的 20 日收益中位数之差 > +1% → RISK_ON，< −1% → RISK_OFF。
排名：0.5×z(20日) + 0.3×z(60日) + 0.2×z(60日超额)。

## Output

`reports/ashare_etf_rotation_YYYYMMDD.md / .json`：排名表 + 攻防轮动 + 闸门状态。

## Resources

- `references/methodology.md` — 池子设计、信号定义与 ETF 交易规则
