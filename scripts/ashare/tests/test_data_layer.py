"""scripts/ashare/tests/test_data_layer.py"""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/ashare
import data_layer as dl


@pytest.mark.parametrize("code", ["000001", "002194", "300750", "600519", "688981", "601318"])
def test_tradable_codes(code):
    assert dl.is_tradable_a_share(code) is True


@pytest.mark.parametrize("code", ["430047", "830799", "920001", "900901", "200002", "689009"])
def test_non_tradable_codes(code):
    # 北交所(4/8/920)、B股(900/200)、CDR(689) 全部排除
    assert dl.is_tradable_a_share(code) is False


def test_symbol_of():
    assert dl.symbol_of("600519") == "sh600519"
    assert dl.symbol_of("002194") == "sz002194"
    with pytest.raises(ValueError):
        dl.symbol_of("430047")


def test_universe_caching(tmp_path, monkeypatch):
    fixture = pd.DataFrame({"code": ["600519", "000001"], "name": ["贵州茅台", "平安银行"]})
    monkeypatch.setattr(dl, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(dl, "UNIVERSE_FILE", tmp_path / "universe.csv")
    monkeypatch.setattr(dl, "_fetch_universe", lambda: fixture)
    df1 = dl.get_universe(refresh=True)
    monkeypatch.setattr(dl, "_fetch_universe", lambda: pytest.fail("不应再次请求网络"))
    df2 = dl.get_universe()
    assert list(df2["code"]) == ["600519", "000001"]
    assert list(df2["symbol"]) == ["sh600519", "sz000001"]
