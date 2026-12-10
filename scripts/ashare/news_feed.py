"""盘前新闻面快照：东财全球快讯 + 财经早餐，关键词分类与影响分级。

数据源（akshare，免费无 key）：
- ak.stock_info_global_em()：东财全球财经快讯（分钟级）
- ak.stock_info_cjzc_em()：东财财经早餐（每日 06:00）

处理：
1. 两源合并，按「发布时间」过滤最近 --hours 小时（默认 24）
2. 标题去重（同标题保留最新一条）
3. 关键词分类到 7 类，给出 HIGH/MEDIUM/LOW 影响等级
4. 按影响等级→时间排序，每类限条数

输出：reports/ashare_news_YYYYMMDD.{md,json}
退出码：恒 0（数据源全失败也出「获取失败」报告，不阻断盘前链路）。

用法：
    python3 scripts/ashare/news_feed.py --output-dir reports/
    python3 scripts/ashare/news_feed.py --hours 12 --max-per-category 6
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[2]

# 类别优先级（先匹配到的优先）
CATEGORY_RULES: list[tuple[str, list[str]]] = [
    (
        "货币政策",
        ["美联储", "央行", "降准", "降息", "加息", "MLF", "逆回购", "公开市场", "流动性投放", "买断式"],
    ),
    (
        "资本市场监管",
        ["证监会", "交易所", "IPO", "立案", "处罚", "退市", "平准基金", "汇金", "印花税", "分红新规"],
    ),
    (
        "宏观政策",
        ["政治局", "国务院", "国常会", "财政部", "发改委", "专项债", "稳市机制", "中央经济工作会议"],
    ),
    ("地缘外贸", ["关税", "制裁", "出口管制", "贸易谈判", "301", "实体清单"]),
    (
        "海外市场",
        ["美股", "纳指", "道指", "标普", "日经", "恒生", "纳斯达克", "欧股",
         "斯托克", "DAX", "亚太指数", "日股"],
    ),
    (
        "汇率商品",
        ["人民币", "汇率", "中间价", "商品期货", "沪银", "沪金", "沪铜", "沪锡",
         "原油", "布伦特", "现货黄金", "现货白银"],
    ),
    ("市场资金", ["A50", "北向", "南向", "ETF", "两融", "融资余额", "外资", "净流入", "净流出"]),
    (
        "行业",
        [
            "半导体", "芯片", "存储", "封装", "晶圆", "算力", "AI", "人工智能",
            "新能源", "光伏", "锂电", "白酒", "航运", "银行", "地产", "医药", "军工",
            "机器人", "稀土", "黄金", "白银", "铜", "钢铁", "煤炭", "石油", "电力",
            "通信", "卫星", "航天", "低空", "脑机",
        ],
    ),
]

HIGH_KEYWORDS = [
    "美联储", "央行", "降准", "降息", "加息", "政治局", "国务院", "证监会", "关税",
    "制裁", "平准基金", "印花税", "汇金", "国常会", "中央经济工作会议",
]
MEDIUM_KEYWORDS = [
    "发改委", "财政部", "MLF", "逆回购", "IPO", "立案", "处罚", "出口管制",
    "ETF", "北向", "A50", "加息", "美股", "纳指",
]


def classify(text: str) -> tuple[str, str]:
    """标题/摘要 → (类别, 影响等级)。类别按优先级取首个命中。"""
    category = "其他"
    for cat, words in CATEGORY_RULES:
        if any(w in text for w in words):
            category = cat
            break
    if any(w in text for w in HIGH_KEYWORDS):
        impact = "HIGH"
    elif any(w in text for w in MEDIUM_KEYWORDS):
        impact = "MEDIUM"
    else:
        impact = "LOW"
    return category, impact


def filter_recent(df: pd.DataFrame, hours: int, now: pd.Timestamp) -> pd.DataFrame:
    """按发布时间过滤最近 hours 小时，标题去重（保留最新），丢弃坏时间戳。"""
    if df.empty:
        return df
    df = df.copy()
    ts = pd.to_datetime(df["发布时间"], errors="coerce")
    df = df[ts.notna()].assign(_ts=ts[ts.notna()])
    df = df[df["_ts"] >= now - pd.Timedelta(hours=hours)]
    df = df.sort_values("_ts", ascending=False).drop_duplicates(subset=["标题"], keep="first")
    return df.drop(columns=["_ts"]).reset_index(drop=True)


def aggregate(df: pd.DataFrame, max_per_category: int = 8) -> list[dict]:
    """分类聚合，按影响等级（HIGH>MEDIUM>LOW）→时间排序，每类限条数。"""
    items: list[dict] = []
    for _, row in df.iterrows():
        title = str(row.get("标题", "")).strip()
        summary = str(row.get("摘要", ""))
        cat, impact = classify(f"{title} {summary}")
        items.append(
            {
                "category": cat,
                "impact": impact,
                "title": title,
                "time": str(row.get("发布时间", ""))[:16],
            }
        )
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    items.sort(key=lambda x: (order[x["impact"]], x["time"]), reverse=False)
    # HIGH 先出；同级别内时间新的在前
    h = [i for i in items if i["impact"] == "HIGH"]
    m = [i for i in items if i["impact"] == "MEDIUM"]
    lo = [i for i in items if i["impact"] == "LOW"]
    for grp in (h, m, lo):
        grp.sort(key=lambda x: x["time"], reverse=True)
    merged = h + m + lo
    # 每类限条数
    counts: dict[str, int] = {}
    out: list[dict] = []
    for it in merged:
        c = it["category"]
        if counts.get(c, 0) >= max_per_category:
            continue
        counts[c] = counts.get(c, 0) + 1
        out.append(it)
    return out


IMPACT_ICON = {"HIGH": "🔴", "MEDIUM": "🟡", "LOW": "⚪"}
CATEGORY_ORDER = [
    "货币政策", "资本市场监管", "宏观政策", "地缘外贸", "海外市场",
    "汇率商品", "市场资金", "行业", "其他",
]


def render_markdown(items: list[dict], date_str: str) -> str:
    lines = [
        f"# A股盘前新闻面（{date_str}）",
        "",
        "> 数据源：东财全球快讯 + 财经早餐（akshare 免费接口）。"
        "关键词分类与影响分级，仅作盘前背景参考，不构成交易建议。",
        "",
    ]
    if not items:
        lines += ["⚠️ 新闻数据获取失败或无最近新闻（数据源不可用时不阻断盘前链路）。", ""]
        return "\n".join(lines) + "\n"
    by_cat: dict[str, list[dict]] = {}
    for it in items:
        by_cat.setdefault(it["category"], []).append(it)
    for cat in CATEGORY_ORDER:
        group = by_cat.get(cat)
        if not group:
            continue
        lines += [f"## {cat}", ""]
        for it in group:
            icon = IMPACT_ICON[it["impact"]]
            lines.append(f"- {icon} [{it['time'][5:]}] {it['title']}")
        lines.append("")
    high = sum(1 for i in items if i["impact"] == "HIGH")
    lines += [f"> 共 {len(items)} 条；HIGH 影响 {high} 条。", ""]
    return "\n".join(lines) + "\n"


def _fetch_em_news() -> pd.DataFrame:
    import akshare as ak

    return ak.stock_info_global_em()


def _fetch_breakfast() -> pd.DataFrame:
    import akshare as ak

    df = ak.stock_info_cjzc_em()
    # 只取最新一期早餐（含当日标题）
    if not df.empty:
        df = df.head(1)
    return df


def fetch_all(hours: int, now: pd.Timestamp) -> tuple[pd.DataFrame, list[str]]:
    """拉取两个数据源并合并过滤。返回 (df, 错误列表)。"""
    frames: list[pd.DataFrame] = []
    errors: list[str] = []
    for name, fn in [("东财快讯", _fetch_em_news), ("财经早餐", _fetch_breakfast)]:
        try:
            df = fn()
            if df is not None and not df.empty:
                frames.append(df)
        except Exception as exc:  # noqa: BLE001 - 数据源失败不阻断
            errors.append(f"{name}: {str(exc)[:80]}")
    if not frames:
        return pd.DataFrame(), errors
    merged = pd.concat(frames, ignore_index=True)
    return filter_recent(merged, hours, now), errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股盘前新闻面快照")
    parser.add_argument("--output-dir", default=str(_REPO_ROOT / "reports"))
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--max-per-category", type=int, default=8)
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    now = pd.Timestamp.now()
    df, errors = fetch_all(args.hours, now)
    items = aggregate(df, args.max_per_category) if not df.empty else []
    for e in errors:
        print(f"警告: {e}", file=sys.stderr)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(items, date_str)
    (out_dir / f"ashare_news_{date_str}.md").write_text(md, encoding="utf-8")
    (out_dir / f"ashare_news_{date_str}.json").write_text(
        json.dumps({"date": date_str, "items": items, "errors": errors}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_news_{date_str}.md/json")
    return 0  # 新闻面恒不阻断链路


if __name__ == "__main__":
    sys.exit(main())