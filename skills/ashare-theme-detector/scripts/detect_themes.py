"""A股主题检测器 CLI：主题成分表 + 本地日线 → 主题强度排名。

用法：
    # 在线模式（默认主题表 references/themes.yaml）
    python3 skills/ashare-theme-detector/scripts/detect_themes.py --output-dir reports/

    # 自定义主题表 / 离线 fixture
    python3 skills/ashare-theme-detector/scripts/detect_themes.py --themes-file my.yaml
    python3 skills/ashare-theme-detector/scripts/detect_themes.py \
        --fixture-dir <bars_dir> --themes-file <yaml> --output-dir <dir>

输出：reports/ashare_themes_YYYYMMDD.{md,json}
退出码：0 成功；1 数据不可用；2 缺少依赖。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import theme_math as tm

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"
DEFAULT_THEMES_FILE = Path(__file__).resolve().parents[1] / "references" / "themes.yaml"


def load_gate(gate_file: Path | None) -> dict | None:
    if gate_file and gate_file.exists():
        return json.loads(gate_file.read_text(encoding="utf-8"))
    return None


def load_themes(path: Path) -> tuple[dict[str, list[dict]], dict[str, str]]:
    """支持两种格式：主题→成员列表（旧），或 主题→{style, members}（新）。"""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    themes: dict[str, list[dict]] = {}
    styles: dict[str, str] = {}
    for name, spec in (data.get("themes") or {}).items():
        if isinstance(spec, list):
            themes[name] = list(spec)
        elif isinstance(spec, dict):
            themes[name] = list(spec.get("members") or [])
            if spec.get("style"):
                styles[name] = str(spec["style"])
    return themes, styles


def _closes_from_file(path: Path) -> list[float] | None:
    if not path.exists():
        return None
    df = pd.read_csv(path)
    if "close" not in df.columns:
        return None
    values = pd.to_numeric(df["close"], errors="coerce").dropna().tolist()
    return values if values else None


def evaluate_themes(
    themes: dict[str, list[dict]], closes_by_code: dict[str, list[float]]
) -> list[dict]:
    stats: list[dict] = []
    leaders_by_theme: dict[str, list[dict]] = {}
    for name, members in themes.items():
        member_metrics: dict[str, dict] = {}
        for m in members:
            code = str(m["code"])
            closes = closes_by_code.get(code)
            if not closes:
                continue
            metrics = tm.stock_metrics(closes)
            if metrics:
                member_metrics[code] = metrics
        stat = tm.theme_metrics(name, member_metrics)
        if stat is None:
            continue
        stats.append(stat)
        leaders_by_theme[name] = tm.leaders(member_metrics, top_n=3)
    ranked = tm.rank_themes(stats)
    for r in ranked:
        r["leaders"] = leaders_by_theme.get(r["theme"], [])
    return ranked


def render_markdown(
    ranked: list[dict], gate: dict | None, date_str: str, rotation: dict | None = None
) -> str:
    lines = [f"# A股主题强度报告（{date_str}）", ""]
    if gate:
        lines.append(f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）")
        lines.append("")
    lines += [
        "> 主题强度 = 0.5·z(20日收益中位数) + 0.3·z(60日收益中位数) + 0.2·宽度归一；"
        "宽度 = 成员在 MA50 上方的占比。",
        "> 信号：LEADING 领涨扩散 / EMERGING 窄基领涨 / FADING 长多短弱 / WEAK 弱势。",
        "",
        "| 排名 | 主题 | 信号 | 得分 | 20日% | 60日% | 宽度% | 成员 | 领涨股 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for i, t in enumerate(ranked, 1):
        leaders = "、".join(f"{x['code']}({x['ret_20d'] * 100:+.1f}%)" for x in t["leaders"])
        lines.append(
            f"| {i} | {t['theme']} | {t['signal']} | {t['score']} "
            f"| {t['ret_20d_median'] * 100:+.2f} | {t['ret_60d_median'] * 100:+.2f} "
            f"| {t['breadth_pct']} | {t['count']} | {leaders} |"
        )
    if rotation and rotation.get("spread_20d") is not None:
        off = rotation.get("offensive", {})
        dfn = rotation.get("defensive", {})
        lines += [
            "",
            "## 风格轮动（进攻 vs 防御）",
            "",
            f"状态：**{rotation['regime']}**（进攻 − 防御 20 日收益差"
            f" {rotation['spread_20d'] * 100:+.2f}%）",
            "",
            "| 桶 | 主题数 | 20日% | 60日% | 宽度% |",
            "|---|---|---|---|---|",
        ]
        for name, bucket in (("进攻", off), ("防御", dfn)):
            if bucket:
                lines.append(
                    f"| {name} | {bucket['count']} | {bucket['ret_20d_median'] * 100:+.2f} "
                    f"| {bucket['ret_60d_median'] * 100:+.2f} | {bucket['breadth_median']} |"
                )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股主题检测（成分表 + 动量/宽度排名）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--themes-file", default=str(DEFAULT_THEMES_FILE))
    parser.add_argument(
        "--gate-file", help="市场闸门 JSON；缺省自动找 data/ashare/market_gate.json"
    )
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--fixture-dir", help="离线模式：从该目录读 <code>.csv 日线")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    themes, styles = load_themes(Path(args.themes_file))
    if not themes:
        print(f"错误: 主题表为空（{args.themes_file}）", file=sys.stderr)
        return 1
    codes = sorted({str(m["code"]) for members in themes.values() for m in members})

    closes_by_code: dict[str, list[float]] = {}
    if args.fixture_dir:
        bars_dir = Path(args.fixture_dir)
        for code in codes:
            closes = _closes_from_file(bars_dir / f"{code}.csv")
            if closes:
                closes_by_code[code] = closes
    else:
        try:
            import akshare  # noqa: F401
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-theme-detector/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        import data_layer as dl

        print(f"补日线缓存（{len(codes)} 只主题成员）...", flush=True)
        res = dl.update_bars_cache(codes, days=160)
        failed = set(res["failed"])
        for code in codes:
            if code in failed:
                continue
            bars = dl.get_daily_bars(code)
            values = pd.to_numeric(bars["close"], errors="coerce").dropna().tolist()
            if values:
                closes_by_code[code] = values
        if not closes_by_code:
            print("错误: 主题成员日线全部缺失", file=sys.stderr)
            return 1

    ranked = evaluate_themes(themes, closes_by_code)
    if not ranked:
        print("警告: 无足够数据的主题（每个成员至少 60 根日线）", file=sys.stderr)
    rotation = tm.bucket_rotation(ranked, styles) if ranked else None

    gate = None
    if not args.no_gate:
        gate_file = Path(args.gate_file) if args.gate_file else GATE_STATE_FILE
        gate = load_gate(gate_file)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(ranked, gate, date_str, rotation)
    (out_dir / f"ashare_themes_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "gate": gate, "themes": ranked, "rotation": rotation}
    (out_dir / f"ashare_themes_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_themes_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
