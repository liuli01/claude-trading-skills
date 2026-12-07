"""A股仓位计算：整手、风险预算、仓位上限、涨跌停价、交易成本。

成本假设（可在 CLI 覆盖）：
- 佣金：成交额 × 0.025%，单笔最低 5 元
- 印花税：仅卖出，成交额 × 0.05%
- 过户费：双向，成交额 × 0.001%
"""

from __future__ import annotations

LOT = 100
COMMISSION_RATE = 0.00025
COMMISSION_MIN = 5.0
STAMP_DUTY_RATE = 0.0005
TRANSFER_FEE_RATE = 0.00001


def size_position(
    entry: float, stop: float, account: float, risk_pct: float, max_position_pct: float
) -> dict:
    risk_per_share = round(entry - stop, 4)
    if risk_per_share <= 0:
        return {
            "shares": 0,
            "capped_by": "invalid_stop",
            "risk_amount": 0.0,
            "position_value": 0.0,
            "risk_per_share": risk_per_share,
        }
    budget = account * risk_pct / 100
    shares = int((budget / risk_per_share) // LOT) * LOT
    capped_by = "risk_budget"
    max_shares = int((account * max_position_pct / 100 / entry) // LOT) * LOT
    if max_shares < shares:
        shares = max(0, max_shares)
        capped_by = "max_position"
    return {
        "shares": shares,
        "capped_by": capped_by,
        "risk_per_share": risk_per_share,
        "risk_amount": round(shares * risk_per_share, 2),
        "position_value": round(shares * entry, 2),
    }


def limit_prices(prev_close: float, board_pct: float) -> tuple[float, float]:
    """涨跌停价（四舍五入到分）。board_pct=10/20/30。"""
    up = round(prev_close * (1 + board_pct / 100) + 1e-9, 2)
    down = round(prev_close * (1 - board_pct / 100) + 1e-9, 2)
    return up, down


def cost_estimate(
    shares: int, price: float, side: str, commission_rate: float = COMMISSION_RATE
) -> dict:
    value = shares * price
    commission = round(max(COMMISSION_MIN, value * commission_rate), 2)
    transfer = round(value * TRANSFER_FEE_RATE, 2)
    stamp = round(value * STAMP_DUTY_RATE, 2) if side == "sell" else 0.0
    total = round(commission + transfer + stamp, 2)
    return {
        "value": round(value, 2),
        "commission": commission,
        "transfer_fee": transfer,
        "stamp_duty": stamp,
        "total": total,
    }


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json
    import sys
    from datetime import datetime
    from pathlib import Path

    parser = argparse.ArgumentParser(description="A股仓位计算（整手/风险预算/涨跌停/成本）")
    parser.add_argument("--entry", type=float, required=True)
    parser.add_argument("--stop", type=float, required=True)
    parser.add_argument("--account", type=float, required=True)
    parser.add_argument("--risk-pct", type=float, default=1.0)
    parser.add_argument("--max-position-pct", type=float, default=20.0)
    parser.add_argument("--prev-close", type=float, help="用于计算涨跌停价")
    parser.add_argument("--board-pct", type=float, default=10.0, help="板别幅度 10/20/30")
    parser.add_argument("--target", type=float, help="计算卖出成本用的目标价")
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    sized = size_position(args.entry, args.stop, args.account, args.risk_pct, args.max_position_pct)
    buy_cost = cost_estimate(sized["shares"], args.entry, "buy")
    sell_cost = cost_estimate(sized["shares"], args.target, "sell") if args.target else None
    limit_up = limit_down = None
    if args.prev_close:
        limit_up, limit_down = limit_prices(args.prev_close, args.board_pct)

    date_str = datetime.now().strftime("%Y%m%d")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "date": date_str,
        **sized,
        "entry": args.entry,
        "stop": args.stop,
        "account": args.account,
        "risk_pct": args.risk_pct,
        "max_position_pct": args.max_position_pct,
        "limit_up": limit_up,
        "limit_down": limit_down,
        "buy_cost": buy_cost,
        "sell_cost": sell_cost,
    }
    (out_dir / f"ashare_position_{date_str}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
