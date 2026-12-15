"""open_auction_advice 开盘竞价建议测试（TDD 先行）。

规则（历史验证：高开日盘中平均下探 1.6~4.1%，盘中+1%限价仅 29~55%
能成交，收盘收跌概率 45~69%）：
- 开盘缺口 ≥2%：SELL_STRONG「开盘直接卖」
- 开盘缺口 1~2%：SELL「开盘直接卖」
- 0.5~1%：WATCH「观察，不触发」
- <0.5%：HOLD「未高开，不触发」
- 竞价未定型（open=0）：用现价代理并标注

同时输出三大指数开盘缺口作为市场背景。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import open_auction_advice as oa


def test_decide_strong_sell():
    level, advice = oa.decide(2.5)
    assert level == "SELL_STRONG"
    assert "开盘" in advice and "卖" in advice


def test_decide_sell():
    level, advice = oa.decide(1.2)
    assert level == "SELL"
    assert "开盘" in advice


def test_decide_boundary_one_percent():
    level, _ = oa.decide(1.0)
    assert level == "SELL"  # ≥1% 触发


def test_decide_watch():
    level, _ = oa.decide(0.8)
    assert level == "WATCH"


def test_decide_hold():
    level, advice = oa.decide(-0.5)
    assert level == "HOLD"
    assert "不触发" in advice


def test_decide_hold_flat():
    level, _ = oa.decide(0.0)
    assert level == "HOLD"


def test_decide_hold_tailwind_when_market_gaps_up():
    # 个股未高开但指数高开≥1%：顺风日不卖在开盘，等尾盘
    level, advice = oa.decide(-0.07, market_gap_up=True)
    assert level == "HOLD_TAILWIND"
    assert "尾盘" in advice


def test_decide_own_gap_beats_tailwind():
    # 个股自身高开≥1% 时，即使指数顺风也按个股规则开盘卖
    level, _ = oa.decide(1.5, market_gap_up=True)
    assert level == "SELL"


def test_decide_mid_gap_with_tailwind_still_watch():
    level, _ = oa.decide(0.7, market_gap_up=True)
    assert level == "WATCH"


def test_parse_quote_line():
    # 腾讯行情行：0~1名称，2代码，3现价，4昨收，5今开，33最高，34最低，32涨跌%
    line = 'v_sh601083="1~锦江航运~601083~14.72~14.78~14.77~31365~17816~13412~14.03~4~14.02~24~14.01~59~14.00~198~13.99~10~14.06~34~14.07~9~14.09~107~14.10~9~14.11~6~~20261210094312~-0.06~-0.41~14.84~14.55~14.72/31365/216420453~31365~21642~0.05~15.12~~14.84~14.55~1.04~6478.02~7177.14~3.28~103.63~84.79~2.05~130~14.51~13.00~16.33~~~-0.17~21642.0453~0.0000~0~   A~GP-A~27.21~1.69~4.47~21.23~7.53~95.51~67.56~0.34~6.83~9.65~6887112834~7630380988~28.26~29.86~6887112834~~~21.21~-0.10~~CNY~0~~93.95~58~";'
    q = oa.parse_quote(lines=[line])["sh601083"]
    assert q["name"] == "锦江航运"
    assert q["price"] == 14.72
    assert q["prev_close"] == 14.78
    assert q["open"] == 14.77


def test_gap_uses_open():
    q = {"prev_close": 10.0, "open": 10.15, "price": 10.10}
    assert abs(oa.gap_pct(q) - 1.5) < 1e-9


def test_gap_pre_auction_uses_price_with_flag():
    q = {"prev_close": 10.0, "open": 0.0, "price": 10.15}
    gap, settled = oa.gap_pct(q, return_flag=True)
    assert abs(gap - 1.5) < 1e-9
    assert settled is False


def test_render_contains_holding_and_rule():
    holdings = [
        {
            "symbol": "sh601083",
            "name": "锦江航运",
            "cost": 14.731,
            "shares": 1700,
            "price": 14.72,
            "prev_close": 14.78,
            "open": 14.77,
            "gap": -0.07,
            "settled": True,
            "level": "HOLD",
            "advice": "未高开：不触发开盘卖",
        }
    ]
    indices = [{"name": "上证指数", "gap": 0.32, "price": 3635.42, "chg": 0.01}]
    md = oa.render_markdown(holdings, indices, "20261210")
    assert "锦江航运" in md
    assert "HOLD" in md
    assert "上证指数" in md
    assert "高开" in md


def test_parse_proxy_lines():
    lines = [
        'var hq_str_hf_CHA50CFD="12589.640,,12590.000,12591.000,12665.000,12574.000,09:18:52,12666.000,12665.000,947571,3,3,2026-12-15,富时中国A50期货,60460"',
        'var hq_str_gb_yinn="三倍做多富时中国ETF,18.1000,-4.03,2026-12-15 09:15:17,-0.7600,18.8200,18.8500,18.0650,50.9550,17.2000"',
        'var hq_str_gb_yang="三倍做空富时中国ETF-Direxion,41.4900,4.09,2026-12-15 09:15:15,1.6300,39.9800,41.5600,39.9000"',
    ]
    out = oa.parse_proxy(lines)
    assert abs(out["a50_pct"] - (-0.6)) < 0.1
    assert out["yinn_pct"] == -4.03
    assert out["yang_pct"] == 4.09


def test_proxy_expectation_buckets():
    assert "34%" in oa.proxy_expectation(2.5)
    assert "42%" in oa.proxy_expectation(-4.5)
    assert "54%" in oa.proxy_expectation(0.0)
    assert oa.proxy_expectation(None) != ""


def test_render_with_proxies():
    md = oa.render_markdown([], [], "20261215", {"a50_pct": -0.6, "yinn_pct": -4.03, "yang_pct": 4.09})
    assert "A50" in md and "YINN" in md and "42%" in md


def test_render_with_nasdaq_drag():
    md = oa.render_markdown(
        [], [], "20261215",
        {"a50_pct": -0.6, "yinn_pct": -4.03, "yang_pct": 4.09, "nasdaq_pct": -1.2},
    )
    assert "行业拖累预估" in md
    assert "半导体" in md


def test_load_pending_orders(tmp_path):
    import json as _json
    payload = {"date": "20261215", "plans": [
        {"code": "601919", "name": "中远海控", "entry": 17.76, "valid_days": 10, "actionable": False}]}
    (tmp_path / "ashare_breakout_plans_20261215.json").write_text(
        _json.dumps(payload), encoding="utf-8")
    import pandas as _pd
    out = oa.load_pending_orders(tmp_path, _pd.Timestamp("2026-12-16"))
    assert len(out) == 1 and out[0]["code"] == "601919" and out[0]["left"] > 0


def test_render_with_pending_section():
    pending = [{"plan_date": "2026-12-15", "code": "601919", "name": "中远海控",
                "entry": 17.76, "left": 9, "actionable": False}]
    md = oa.render_markdown([], [], "20261216", None, pending)
    assert "有效挂单清单" in md and "勿撤" in md and "中远海控" in md


def test_render_empty_holdings():
    md = oa.render_markdown([], [], "20261210")
    assert "无持仓" in md or "无" in md


# ── 缺口决策卡（高开/低开研究体系落地）──────────────────────


def test_playbook_kc50_gapup_never_chase():
    # 科创50 高开任何档位都不追（历史高走概率 45%/近低 37%）
    st = oa.gap_playbook(gap=0.8, dist_low30=20.0, vol_ratio_prev=1.6, is_kc50=True)
    assert st["action"] == "AVOID_CHASE"


def test_playbook_gapup_near_low_wait():
    # 高开 + 距30日低≤5%：不追开盘，等回落（深证/创业板高走概率47~49%）
    st = oa.gap_playbook(gap=0.8, dist_low30=3.0, vol_ratio_prev=1.2, is_kc50=False)
    assert st["action"] == "WAIT_PULLBACK"


def test_playbook_gapup_far_low_volume_open_buy():
    # 高开 + 脱离低点 + 前日放量≥1.5：开盘买（历史期望+2.0~2.9%）
    st = oa.gap_playbook(gap=0.8, dist_low30=18.0, vol_ratio_prev=1.6, is_kc50=False)
    assert st["action"] == "OPEN_BUY"


def test_playbook_gapup_far_low_no_volume_watch():
    st = oa.gap_playbook(gap=0.8, dist_low30=18.0, vol_ratio_prev=1.0, is_kc50=False)
    assert st["action"] == "WATCH"


def test_playbook_small_gap_down():
    # 小低开 -1~-2%：上证50 +1%止盈观察级
    st = oa.gap_playbook(gap=-1.2, dist_low30=10.0, vol_ratio_prev=1.0, is_kc50=False)
    assert st["action"] == "SMALL_GAP_DOWN"


def test_playbook_big_gap_down_skip():
    # 大低开 ≤-2%：不接（跌穿-4%概率70%）
    st = oa.gap_playbook(gap=-2.5, dist_low30=10.0, vol_ratio_prev=1.0, is_kc50=False)
    assert st["action"] == "SKIP_BIG_GAP"


def test_playbook_flat():
    st = oa.gap_playbook(gap=0.1, dist_low30=10.0, vol_ratio_prev=1.0, is_kc50=False)
    assert st["action"] == "NONE"


def test_index_context_dist120_with_long_history():
    import pandas as pd

    n = 140
    closes = [100.0 + i * 0.1 for i in range(n)]
    bars = pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=n, freq="D"),
            "open": closes,
            "close": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "amount": [1000.0] * n,
        }
    )
    ctx = oa.index_context(bars)
    assert ctx["dist_low120"] is not None
    assert ctx["dist_low120"] > 0


def test_index_context_from_bars():
    # 从日线序列计算距30日低点与前一日量比
    import pandas as pd

    closes = [100.0 + i * 0.2 for i in range(40)]
    lows = [c * 0.99 for c in closes]
    vols = [1000.0] * 39 + [2000.0]
    bars = pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=40, freq="D"),
            "open": closes,
            "close": closes,
            "high": [c * 1.01 for c in closes],
            "low": lows,
            "amount": vols,
        }
    )
    ctx = oa.index_context(bars)
    assert ctx["dist_low30"] is not None
    assert "dist_low120" in ctx
    assert ctx["vol_ratio_prev"] is not None
    # 末日成交量2000 / 前20日均值1000 = 2.0
    assert abs(ctx["vol_ratio_prev"] - 2.0) < 0.1