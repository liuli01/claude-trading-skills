"""A股机构流向检测 CLI：龙虎榜机构净买 + 机构持股季度变化 + 股东户数变化。

用法：
    python3 skills/ashare-institutional-flow/scripts/detect_institutional_flow.py \
        --days 30 --top 50 --output-dir reports/

    # 离线 fixture（lhb/institute/holders CSV）
    python3 skills/ashare-institutional-flow/scripts/detect_institutional_flow.py \
        --fixture-dir <dir> --output-dir <dir>

输出：reports/ashare_institutional_flow_YYYYMMDD.{md,json}
退出码：0 成功；1 数据不可用；2 缺少依赖。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flow_math as fm

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REPO_SCRIPTS = _REPO_ROOT / "scripts"
_ASHARE = _REPO_SCRIPTS / "ashare"
for p in (str(_ASHARE), str(_REPO_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

GATE_STATE_FILE = _REPO_ROOT / "data" / "ashare" / "market_gate.json"


def _load_json(path: Path | None) -> dict | None:
    if path and path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def quarter_symbols(today: str, count: int = 5) -> list[str]:
    d = pd.Timestamp(today)
    year, q = d.year, (d.month - 1) // 3 + 1
    out = []
    for _ in range(count):
        out.append(f"{year}{q}")
        q -= 1
        if q == 0:
            year -= 1
            q = 4
    return out


def build_lhb_scores(lhb: pd.DataFrame) -> dict[str, dict]:
    if lhb is None or lhb.empty:
        return {}
    out: dict[str, dict] = {}
    for _, r in lhb.iterrows():
        code = str(r.get("代码", "")).strip()
        if not code:
            continue
        ratio = pd.to_numeric(r.get("机构净买额占总成交额比"), errors="coerce")
        prev = out.get(code, {"ratio_sum": 0.0, "net_sum": 0.0, "name": r.get("名称", "")})
        prev["ratio_sum"] += float(ratio) if pd.notna(ratio) else 0.0
        net = pd.to_numeric(r.get("机构买入净额"), errors="coerce")
        prev["net_sum"] += float(net) if pd.notna(net) else 0.0
        out[code] = prev
    return out


def build_institute_map(inst: pd.DataFrame) -> dict[str, float]:
    if inst is None or inst.empty:
        return {}
    out: dict[str, float] = {}
    for _, r in inst.iterrows():
        code = str(r.get("证券代码", "")).strip()
        delta = pd.to_numeric(r.get("持股比例增幅"), errors="coerce")
        if code and pd.notna(delta):
            out[code] = float(delta)
    return out


def build_holders_map(holders: pd.DataFrame) -> dict[str, float]:
    if holders is None or holders.empty:
        return {}
    out: dict[str, float] = {}
    for _, r in holders.iterrows():
        code = str(r.get("代码", "")).strip()
        delta = pd.to_numeric(r.get("股东户数-增减比例"), errors="coerce")
        if code and pd.notna(delta):
            out[code] = float(delta)
    return out


def build_candidates(
    lhb_map: dict, inst_map: dict, holders_map: dict, names: dict, top: int
) -> list[dict]:
    universe = (
        set(lhb_map)
        | {c for c, d in inst_map.items() if d >= 0.2}
        | {c for c, d in holders_map.items() if d <= -2}
    )

    def _valid_name(code: str, name: str) -> bool:
        return bool(name) and name != code and "ST" not in name and "退" not in name

    cands: list[dict] = []
    for code in universe:
        lhb = lhb_map.get(code)
        inst = inst_map.get(code)
        holders = holders_map.get(code)
        name = names.get(code) or (lhb or {}).get("name", "")
        if not _valid_name(code, name):
            continue
        scored = fm.composite(
            fm.score_lhb(lhb["ratio_sum"] if lhb else None),
            fm.score_institute(inst),
            fm.score_holders(holders),
        )
        if scored["score"] is None:
            continue
        cands.append(
            {
                "code": code,
                "name": name,
                "lhb_net_ratio_pct": round(lhb["ratio_sum"], 2) if lhb else None,
                "institute_delta_pp": round(inst, 2) if inst is not None else None,
                "holders_delta_pct": round(holders, 2) if holders is not None else None,
                **scored,
            }
        )
    cands.sort(key=lambda c: (-(c["score"] or 0), c["code"]))
    return cands[:top]


def render_markdown(cands: list[dict], gate: dict | None, date_str: str, days: int) -> str:
    lines = [f"# A股机构流向（{date_str}）", ""]
    if gate:
        lines += [f"> 市场闸门: {gate['level']}（新仓上限 {gate['position_cap_pct']}%）", ""]
    lines += [
        f"> 近 {days} 天龙虎榜机构净买 + 最新季度机构持股变化 + 股东户数变化；"
        "缺失成分按可用权重归一。",
        "",
        "| 代码 | 名称 | 等级 | 总分 | 龙虎榜净买占比% | 机构持股Δpp | 户数变化% |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in cands:
        lines.append(
            f"| {c['code']} | {c['name']} | {c['grade']} | {c['score']} "
            f"| {c['lhb_net_ratio_pct']} | {c['institute_delta_pp']} "
            f"| {c['holders_delta_pct']} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A股机构流向（龙虎榜+机构持股+股东户数）")
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--days", type=int, default=30, help="龙虎榜回看自然日")
    parser.add_argument("--top", type=int, default=50)
    parser.add_argument("--gate-file", default=str(GATE_STATE_FILE))
    parser.add_argument("--no-gate", action="store_true")
    parser.add_argument("--fixture-dir", help="离线模式：lhb/institute/holders CSV")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    names: dict[str, str] = {}
    if args.fixture_dir:
        fix = Path(args.fixture_dir)
        lhb = pd.read_csv(fix / "lhb.csv", dtype={"代码": str})
        inst = pd.read_csv(fix / "institute.csv", dtype={"证券代码": str})
        holders = pd.read_csv(fix / "holders.csv", dtype={"代码": str})
        for df, code_col, name_col in ((lhb, "代码", "名称"), (holders, "代码", "名称")):
            names.update(dict(zip(df[code_col], df[name_col])))
    else:
        try:
            import akshare as ak
        except ImportError:
            print(
                "错误: 缺少依赖 akshare。安装: pip install -r "
                "skills/ashare-institutional-flow/requirements.txt",
                file=sys.stderr,
            )
            sys.exit(2)
        today = datetime.now().strftime("%Y-%m-%d")
        start = (datetime.now() - timedelta(days=args.days)).strftime("%Y%m%d")
        try:
            lhb = ak.stock_lhb_jgmmtj_em(start_date=start, end_date=today.replace("-", ""))
        except Exception as exc:
            print(f"警告: 龙虎榜获取失败（{exc}），仅用季度/户数数据", file=sys.stderr)
            lhb = pd.DataFrame()
        inst = pd.DataFrame()
        for q in quarter_symbols(today):
            try:
                inst = ak.stock_institute_hold(symbol=q)
                if inst is not None and not inst.empty:
                    print(f"机构持股季度: {q}（{len(inst)} 只）", flush=True)
                    break
            except Exception:
                continue
        try:
            holders = ak.stock_zh_a_gdhs(symbol="最新")
        except Exception as exc:
            print(f"警告: 股东户数获取失败（{exc}）", file=sys.stderr)
            holders = pd.DataFrame()
        if holders is not None and not holders.empty:
            names.update(dict(zip(holders["代码"].astype(str), holders["名称"])))
        if lhb is not None and not lhb.empty:
            names.update(dict(zip(lhb["代码"].astype(str), lhb["名称"])))

    cands = build_candidates(
        build_lhb_scores(lhb),
        build_institute_map(inst),
        build_holders_map(holders),
        names,
        args.top,
    )
    gate = None if args.no_gate else _load_json(Path(args.gate_file))

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render_markdown(cands, gate, date_str, args.days)
    (out_dir / f"ashare_institutional_flow_{date_str}.md").write_text(md, encoding="utf-8")
    payload = {"date": date_str, "gate": gate, "days": args.days, "candidates": cands}
    (out_dir / f"ashare_institutional_flow_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(md)
    print(f"报告已保存: {out_dir}/ashare_institutional_flow_{date_str}.md/json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
