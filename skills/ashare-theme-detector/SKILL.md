---
name: ashare-theme-detector
description: A股主题检测器：用自维护主题成分表 + 本地日线计算各主题 20/60 日收益中位数与 MA50 宽度，跨主题 z 分排名并输出 LEADING/EMERGING/FADING/WEAK 信号与领涨股。Use when the user asks about A股板块轮动、主题强弱、题材热度、板块排名.
---

# A股主题检测器（ashare-theme-detector）

移植自美股技能 `theme-detector`。美股版依赖 FINVIZ 动态选股；A股版因东财板块
接口不稳定，改为**自维护主题成分表**（`references/themes.yaml`，11 个主题）
+ 本地日线计算，用户可随时增删主题与成员。

## When to Use

- 判断当前哪些主题在领涨（LEADING）、哪些窄基领涨（EMERGING）、哪些在退潮（FADING/WEAK）
- 主题内挑领涨股作为个股研究入口
- 与市场闸门联动：CAUTION/HIGH 时优先看 LEADING 主题的缩量回调

## Script Usage

```bash
# 在线模式（默认主题表）
python3 skills/ashare-theme-detector/scripts/detect_themes.py --output-dir reports/

# 自定义主题表
python3 skills/ashare-theme-detector/scripts/detect_themes.py --themes-file my_themes.yaml

# 离线 fixture
python3 skills/ashare-theme-detector/scripts/detect_themes.py \
  --fixture-dir <bars_dir> --themes-file <yaml> --output-dir <dir>
```

## Method

1. 每个成员算 20 日/60 日收益与是否站上 MA50（至少 60 根日线）。
2. 主题聚合：收益取**中位数**（抗个别极端股），宽度 = 站上 MA50 的成员占比。
3. 跨主题 z 归一后打分：`0.5·z(20日) + 0.3·z(60日) + 0.2·宽度归一`。
4. 信号：
   - LEADING：20 日收益 >0 且宽度 ≥60%
   - EMERGING：20 日收益 >0 但宽度 <60%（窄基领涨，尚未扩散）
   - FADING：20 日 ≤0 但 60 日 >0
   - WEAK：20/60 日均 ≤0
5. 输出每个主题的领涨前 3 只（按 20 日涨幅）。
6. **风格轮动**：主题表可标注 `style: offensive/defensive`，报告按两个桶聚合
   20/60 日收益中位数并给出 RISK_ON / NEUTRAL / RISK_OFF（进攻−防御 20 日收益差
   > +1% / 在 ±1% 内 / < −1%）。

## Output

`reports/ashare_themes_YYYYMMDD.md / .json`：主题排名、信号、得分、收益中位数、
宽度、成员数、领涨股、风格轮动摘要；头部含闸门状态。

## Resources

- `references/themes.yaml` — 自维护主题成分表（等权，建议每主题 5–15 只龙头；可标注 style）
- `references/methodology.md` — 指标定义、信号规则、风格轮动与局限
