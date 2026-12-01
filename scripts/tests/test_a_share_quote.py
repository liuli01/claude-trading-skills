"""Tests for scripts/a_share_quote.py.

Fixtures are real responses captured from https://qt.gtimg.cn on 2026-12-01.
"""

import importlib.util
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "a_share_quote.py"
spec = importlib.util.spec_from_file_location("a_share_quote", MODULE_PATH)
aq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aq)

# --- Real fixtures captured 2026-12-01 10:28:51 (GBK-decoded) ---

MTAI_LINE = 'v_sh600519="1~贵州茅台~600519~1463.41~1465.50~1464.33~11827~5653~6173~1463.47~2~1463.44~1~1463.42~1~1463.39~1~1463.27~1~1464.83~4~1464.96~1~1465.00~5~1465.19~4~1465.34~4~~20261201102851~-2.09~-0.14~1471.10~1450.10~1463.41/11827/1727510455~11827~172751~0.09~22.27~~1471.10~1450.10~1.43~18293.82~18293.82~6.75~1612.05~1318.95~1.15~-12~1460.67~21.28~22.22~~~-0.06~172751.0455~0.0000~0~   A~GP-A~8.47~0.23~3.55~30.29~26.74~1539.98~1151.01~0.39~-1.12~12.61~1250081601~1250081601~-50.00~6.90~1250081601~~~4.83~0.00~~CNY~0~___D__F__N~1463.08~5~";'

PINGAN_LINE = 'v_sz000001="51~平安银行~000001~12.15~12.22~12.16~490907~224325~266319~12.14~606~12.13~608~12.12~1618~12.11~4193~12.10~13584~12.15~60~12.16~1363~12.17~787~12.18~1208~12.19~1332~~20261201102851~-0.07~-0.57~12.25~12.06~12.15/490907/596392051~490907~59639~0.25~5.42~~12.25~12.06~1.55~2357.79~2357.82~0.49~13.44~11.00~1.15~15859~12.15~4.51~5.53~~~0.03~59639.2051~0.0000~0~   A~GP-A~12.49~-1.22~5.01~7.81~0.73~12.51~9.74~-0.82~3.23~5.92~19405684991~19405918198~62.54~19.69~19405684991~~~9.65~-0.08~~CNY~0~~12.06~8944~";'

SSE_INDEX_LINE = 'v_sh000001="1~上证指数~000001~3658.19~3674.49~3644.20~250664773~0~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~0.00~0~~20261201102851~-16.30~-0.44~3663.53~3640.41~3658.19/250664773/429900621973~250664773~42990062~0.52~16.69~~3663.53~3640.41~0.63~575686.85~641708.79~0.00~-1~-1~1.89~0~3652.66~~~~~~42990062.1973~0.0000~0~ ~ZS~-7.83~3.09~~~~4258.86~3455.04~2.05~1.39~-8.23~4865996192188~~14.19~-10.70~4865996192188~~~-6.54~-0.07~~CNY~0~~0.00~0~";'


# --- normalize_symbol ---


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("600519", "sh600519"),
        ("000001", "sz000001"),
        ("300750", "sz300750"),
        ("688981", "sh688981"),
        ("600519.SH", "sh600519"),
        ("000001.SZ", "sz000001"),
        ("SH600519", "sh600519"),
        ("sz000001", "sz000001"),
        ("sh000001", "sh000001"),
    ],
)
def test_normalize_symbol(raw, expected):
    assert aq.normalize_symbol(raw) == expected


def test_normalize_symbol_rejects_garbage():
    with pytest.raises(ValueError):
        aq.normalize_symbol("not-a-stock")
    with pytest.raises(ValueError):
        aq.normalize_symbol("")


# --- parse_tencent_response ---


def test_parse_stock_quote_fields():
    quotes, errors = aq.parse_tencent_response(MTAI_LINE)
    assert errors == []
    assert len(quotes) == 1
    q = quotes[0]
    assert q["symbol"] == "sh600519"
    assert q["name"] == "贵州茅台"
    assert q["price"] == pytest.approx(1463.41)
    assert q["prev_close"] == pytest.approx(1465.50)
    assert q["open"] == pytest.approx(1464.33)
    assert q["high"] == pytest.approx(1471.10)
    assert q["low"] == pytest.approx(1450.10)
    assert q["change"] == pytest.approx(-2.09)
    assert q["change_pct"] == pytest.approx(-0.14)
    assert q["volume_lots"] == 11827
    assert q["turnover_wan"] == pytest.approx(172751.0)
    assert q["turnover_rate"] == pytest.approx(0.09)
    assert q["pe_ttm"] == pytest.approx(22.27)
    assert q["pb"] == pytest.approx(6.75)
    assert q["total_mv_yi"] == pytest.approx(18293.82)
    assert q["limit_up"] == pytest.approx(1612.05)
    assert q["limit_down"] == pytest.approx(1318.95)
    assert q["quote_time"] == "2026-12-01T10:28:51"
    assert q["is_index"] is False
    assert q["source"] == "tencent_qt_gtimg_cn"


def test_parse_bid_ask_depth():
    quotes, _ = aq.parse_tencent_response(MTAI_LINE)
    q = quotes[0]
    assert q["bids"][0] == [1463.47, 2]
    assert q["bids"][4] == [1463.27, 1]
    assert len(q["bids"]) == 5
    assert q["asks"][0] == [1464.83, 4]
    assert q["asks"][4] == [1465.34, 4]
    assert len(q["asks"]) == 5


def test_parse_index_quote():
    quotes, errors = aq.parse_tencent_response(SSE_INDEX_LINE)
    assert errors == []
    q = quotes[0]
    assert q["symbol"] == "sh000001"
    assert q["name"] == "上证指数"
    assert q["is_index"] is True
    assert q["price"] == pytest.approx(3658.19)
    assert q["change_pct"] == pytest.approx(-0.44)
    # 指数没有真实买卖盘，全零档位应被过滤为空列表
    assert q["bids"] == []
    assert q["asks"] == []


def test_parse_multiple_lines():
    text = f"{MTAI_LINE}\n{PINGAN_LINE}\n{SSE_INDEX_LINE}\n"
    quotes, errors = aq.parse_tencent_response(text)
    assert errors == []
    assert [q["symbol"] for q in quotes] == ["sh600519", "sz000001", "sh000001"]


def test_parse_malformed_line_goes_to_errors():
    text = 'v_sh999999="bad~record";\n' + MTAI_LINE
    quotes, errors = aq.parse_tencent_response(text)
    assert len(quotes) == 1
    assert len(errors) == 1
    assert "sh999999" in errors[0]


def test_parse_empty_response():
    quotes, errors = aq.parse_tencent_response("v_pv_none_match=\"1~\";\n")
    assert quotes == []
    assert errors == []


# --- chunked ---


def test_chunked():
    items = list(range(120))
    chunks = list(aq.chunked(items, 50))
    assert [len(c) for c in chunks] == [50, 50, 20]
    assert list(aq.chunked([], 50)) == []
