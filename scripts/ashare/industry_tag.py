"""行业粗分与「外盘坏夜」行业拖累映射。

行业分类：按股票名称关键词（医药/半导体/其他）——粗分，仅用于外盘
否决分级，不用于其他判断。

拖累映射（2026-12-15 回测，371 个交易日，纳指隔夜 → 次日 A 股行业
日中位收益均值）：
  纳指 ≤-1.5%: 医药 -0.51% / 半导体 -1.14% / 其他 -0.80%
  纳指 -1.5~-0.5%:          -0.44 / -0.66 / -0.41
  纳指 ±0.5%:               -0.26 / -0.29 / -0.32
  纳指 0.5~1.5%:            +0.07 / +0.05 / +0.08
  纳指 ≥+1.5%:              +0.21 / +0.81 / +0.39
（区间内线性插值；该结论对「当日方向」有效，对突破5日成败无区分度）
"""

from __future__ import annotations

PHARMA_KEYWORDS = ("药", "医", "生物")
SEMI_KEYWORDS = ("半导", "芯", "微电子", "集成", "光电")
# 名称不含关键词的知名半导体公司（粗名录，仅用于外盘否决分级）
SEMI_NAMES = (
    "澜起", "华虹", "兆易", "寒武纪", "海光", "韦尔", "中微", "拓荆", "北方华创",
    "晶晨", "瑞芯", "全志", "富瀚", "圣邦", "卓胜", "君正", "江波龙", "佰维",
    "长电", "通富", "长鑫", "闻泰", "士兰", "华峰测控", "精测", "盛美", "中科飞测",
)

# (纳指隔夜下界, 医药, 半导体, 其他)
DRAG_TABLE = [
    (-99.0, -0.51, -1.14, -0.80),
    (-1.5, -0.44, -0.66, -0.41),
    (-0.5, -0.26, -0.29, -0.32),
    (0.5, 0.07, 0.05, 0.08),
    (1.5, 0.21, 0.81, 0.39),
]


def classify(name: str) -> str:
    """股票名称 → 医药 / 半导体 / 其他。"""
    if any(k in name for k in PHARMA_KEYWORDS):
        return "医药"
    if any(k in name for k in SEMI_KEYWORDS) or any(n in name for n in SEMI_NAMES):
        return "半导体"
    return "其他"


def industry_drag(nasdaq_pct: float) -> dict:
    """纳指隔夜涨跌 → 各行业当日拖累/增益预估（区间线性插值）。"""
    lower = DRAG_TABLE[0]
    upper = DRAG_TABLE[-1]
    if nasdaq_pct <= lower[0]:
        return {"医药": lower[1], "半导体": lower[2], "其他": lower[3]}
    for i in range(len(DRAG_TABLE) - 1):
        lo, hi = DRAG_TABLE[i], DRAG_TABLE[i + 1]
        if lo[0] <= nasdaq_pct < hi[0]:
            span = hi[0] - lo[0]
            w = 0.0 if span == 0 else (nasdaq_pct - lo[0]) / span
            return {
                "医药": round(lo[1] + (hi[1] - lo[1]) * w, 2),
                "半导体": round(lo[2] + (hi[2] - lo[2]) * w, 2),
                "其他": round(lo[3] + (hi[3] - lo[3]) * w, 2),
            }
    return {"医药": upper[1], "半导体": upper[2], "其他": upper[3]}


def sell_bias_policy(industry: str) -> str:
    """SELL_BIAS 日处理：观望（veto）。2022-2026 多年度验证：坏夜后突破
    5日均值 医药-2.19%/半导体-1.94%/其他-2.33%，胜率34~37%，三行业一致，
    逐年为负（2024 年 -7.4~-7.9%）。“400天窗口无惩罚”结论系短窗口假象。"""
    return "veto"
