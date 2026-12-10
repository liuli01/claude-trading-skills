"""news_feed 盘前新闻面测试（TDD 先行）。

规则：
- 拉取东财全球快讯 + 财经早餐，按发布时间过滤最近 N 小时
- 关键词分类到 7 个类别（货币政策/资本市场监管/宏观政策/地缘外贸/
  海外市场/市场资金/行业），按命中词给出 HIGH/MEDIUM/LOW 影响等级
- 按影响等级→时间排序，每类限条数
- 两个数据源都失败时仍出「数据获取失败」报告并退出 0（不阻断盘前链路）
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import news_feed as nf


def _news(rows):
    """rows: [(标题, 发布时间)]"""
    return pd.DataFrame(
        {"标题": [r[0] for r in rows], "摘要": [r[0] for r in rows], "发布时间": [r[1] for r in rows]}
    )


# ── 分类器 ──────────────────────────────────────────────


def test_classify_monetary_policy_high():
    cat, imp = nf.classify("美联储如期加息25个基点，点阵图显示明年还会加息两次")
    assert cat == "货币政策"
    assert imp == "HIGH"


def test_classify_cb_dr():
    cat, imp = nf.classify("央行今日将开展8000亿元买断式逆回购操作")
    assert cat == "货币政策"
    assert imp == "HIGH"


def test_classify_regulator():
    cat, imp = nf.classify("证监会拟立处罚新规，严打内幕交易老鼠仓")
    assert cat == "资本市场监管"
    assert imp == "HIGH"


def test_classify_macro_policy():
    cat, imp = nf.classify("中共中央政治局：完善资本市场稳市机制，促进资本市场平稳健康发展")
    assert cat == "宏观政策"
    assert imp == "HIGH"


def test_classify_geopolitics():
    cat, imp = nf.classify("美国将宣布对中国商品加征关税，外交部回应")
    assert cat == "地缘外贸"
    assert imp == "HIGH"


def test_classify_overseas_market():
    cat, imp = nf.classify("美股三大指数集体收涨，纳指涨0.84%")
    assert cat == "海外市场"


def test_classify_market_flow():
    cat, imp = nf.classify("富时中国A50指数期货盘初涨0.51%")
    assert cat == "市场资金"


def test_classify_industry():
    cat, imp = nf.classify("SK海力士拟在马来西亚建设存储芯片封装基地")
    assert cat == "行业"


def test_classify_other_low():
    cat, imp = nf.classify("全国多地迎来降温天气，供暖需求上升")
    assert cat == "其他"
    assert imp == "LOW"


def test_classify_priority_monetary_over_industry():
    # 同时含「美联储」和「黄金」→ 货币政策优先（类别有优先级）
    cat, _ = nf.classify("美联储加息落地，黄金价格震荡")
    assert cat == "货币政策"


# ── 时间过滤与去重 ───────────────────────────────────────


def test_filter_recent():
    df = _news(
        [
            ("新闻A", "2026-12-10 09:00:00"),
            ("新闻B", "2026-12-09 15:00:00"),
            ("新闻C", "2026-12-01 09:00:00"),  # 太久远
        ]
    )
    now = pd.Timestamp("2026-12-10 09:10:00")
    out = nf.filter_recent(df, hours=24, now=now)
    assert set(out["标题"]) == {"新闻A", "新闻B"}


def test_dedup_titles():
    df = _news(
        [
            ("同一条新闻", "2026-12-10 08:00:00"),
            ("同一条新闻", "2026-12-10 08:05:00"),
        ]
    )
    now = pd.Timestamp("2026-12-10 09:10:00")
    out = nf.filter_recent(df, hours=24, now=now)
    assert len(out) == 1


def test_filter_bad_timestamp_dropped():
    df = _news([("坏时间", "not-a-date"), ("好新闻", "2026-12-10 08:00:00")])
    now = pd.Timestamp("2026-12-10 09:10:00")
    out = nf.filter_recent(df, hours=24, now=now)
    assert list(out["标题"]) == ["好新闻"]


# ── 聚合与渲染 ─────────────────────────────────────────


def test_aggregate_sorts_high_first():
    df = _news(
        [
            ("沪银涨超3%", "2026-12-10 09:02:00"),
            ("美联储加息25个基点", "2026-12-10 06:00:00"),
        ]
    )
    now = pd.Timestamp("2026-12-10 09:10:00")
    out = nf.filter_recent(df, hours=24, now=now)
    agg = nf.aggregate(out)
    assert agg[0]["category"] == "货币政策"  # HIGH 优先
    assert agg[0]["impact"] == "HIGH"


def test_aggregate_caps_per_category():
    rows = [(f"央行新闻{i}", f"2026-12-10 08:{i:02d}:00") for i in range(15)]
    df = _news(rows)
    now = pd.Timestamp("2026-12-10 09:10:00")
    out = nf.filter_recent(df, hours=24, now=now)
    agg = nf.aggregate(out, max_per_category=5)
    monetary = [g for g in agg if g["category"] == "货币政策"]
    assert len(monetary) == 5


def test_render_markdown_contains_sections():
    items = [
        {"category": "货币政策", "impact": "HIGH", "title": "美联储加息25bp", "time": "2026-12-10 06:00"},
        {"category": "市场资金", "impact": "MEDIUM", "title": "A50期货涨0.51%", "time": "2026-12-10 09:02"},
    ]
    md = nf.render_markdown(items, "20261210")
    assert "货币政策" in md
    assert "美联储加息25bp" in md
    assert "A50期货涨0.51%" in md


def test_render_empty_shows_failure_notice():
    md = nf.render_markdown([], "20261210")
    assert "无数据" in md or "获取失败" in md