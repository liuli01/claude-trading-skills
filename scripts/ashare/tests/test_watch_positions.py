"""scripts/ashare/tests/test_watch_positions.py"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/ashare
import watch_positions as wp


def _write(path: Path, payload: dict) -> Path:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def test_load_watchlist_preserves_order_and_normalizes_rules(tmp_path):
    path = _write(
        tmp_path / "watchlist.json",
        {
            "watchlist": [
                {
                    "symbol": "sh000001",
                    "name": "上证指数",
                    "rules": [["below_pct", -1.0, "大盘弱势"]],
                },
                {
                    "symbol": "sz002708",
                    "name": "光洋股份",
                    "rules": [
                        ["above", 30.97, "买点触发", 1.5],
                        ["below", 29.42, "止损触发"],
                    ],
                },
            ]
        },
    )

    watchlist = wp.load_watchlist(path)

    assert list(watchlist) == ["sh000001", "sz002708"]
    assert watchlist["sh000001"]["name"] == "上证指数"
    assert watchlist["sz002708"]["rules"] == [
        ("above", 30.97, "买点触发", 1.5),
        ("below", 29.42, "止损触发", 0.0),
    ]


def test_load_watchlist_missing_file_raises_watchlist_error(tmp_path):
    with pytest.raises(wp.WatchlistError, match="不存在"):
        wp.load_watchlist(tmp_path / "missing.json")


def test_load_watchlist_rejects_unknown_direction(tmp_path):
    path = _write(
        tmp_path / "watchlist.json",
        {"watchlist": [{"symbol": "sh000001", "name": "上证指数", "rules": [["横盘", 1, "x"]]}]},
    )

    with pytest.raises(wp.WatchlistError, match="方向"):
        wp.load_watchlist(path)


def test_load_watchlist_rejects_empty_list(tmp_path):
    path = _write(tmp_path / "watchlist.json", {"watchlist": []})

    with pytest.raises(wp.WatchlistError, match="为空"):
        wp.load_watchlist(path)


def test_load_watchlist_rejects_non_numeric_level(tmp_path):
    path = _write(
        tmp_path / "watchlist.json",
        {
            "watchlist": [
                {"symbol": "sh000001", "name": "上证指数", "rules": [["above", "高", "x"]]}
            ]
        },
    )

    with pytest.raises(wp.WatchlistError, match="数值"):
        wp.load_watchlist(path)


def test_evaluate_above_without_volume_prints_warning_not_alert():
    watchlist = {"sz002708": {"name": "光洋股份", "rules": [("above", 30.97, "买点触发", 1.5)]}}
    quotes = [{"symbol": "sz002708", "price": 31.5, "change_pct": 3.0, "volume_ratio": 1.0}]

    lines, fired = wp.evaluate(quotes, watchlist, set())

    assert not any(line.startswith("ALERT") for line in lines)
    assert any("量比" in line for line in lines)
    assert fired == set()


def test_evaluate_above_fires_when_volume_confirms():
    watchlist = {"sz002708": {"name": "光洋股份", "rules": [("above", 30.97, "买点触发", 1.5)]}}
    quotes = [{"symbol": "sz002708", "price": 31.5, "change_pct": 3.0, "volume_ratio": 1.8}]

    lines, fired = wp.evaluate(quotes, watchlist, set())

    assert any(line.startswith("ALERT") and "买点触发" in line for line in lines)
    assert fired == {"sz002708:above:30.97"}


def test_evaluate_dedups_already_fired_rules():
    watchlist = {"sz002708": {"name": "光洋股份", "rules": [("above", 30.97, "买点触发", 1.5)]}}
    quotes = [{"symbol": "sz002708", "price": 31.5, "change_pct": 3.0, "volume_ratio": 1.8}]

    lines, fired = wp.evaluate(quotes, watchlist, {"sz002708:above:30.97"})

    assert not any(line.startswith("ALERT") for line in lines)
    assert fired == {"sz002708:above:30.97"}


def test_evaluate_below_pct_uses_index_change():
    watchlist = {"sh000001": {"name": "上证指数", "rules": [("below_pct", -1.0, "大盘弱势", 0.0)]}}
    quotes = [{"symbol": "sh000001", "price": 3600.0, "change_pct": -1.2, "volume_ratio": None}]

    lines, fired = wp.evaluate(quotes, watchlist, set())

    assert any(line.startswith("ALERT") and "大盘弱势" in line for line in lines)
    assert fired == {"sh000001:below_pct:-1.0"}


def test_evaluate_below_compares_price():
    watchlist = {"sz002708": {"name": "光洋股份", "rules": [("below", 29.42, "止损触发", 0.0)]}}
    quotes = [{"symbol": "sz002708", "price": 29.0, "change_pct": -2.0, "volume_ratio": None}]

    lines, fired = wp.evaluate(quotes, watchlist, set())

    assert any(line.startswith("ALERT") and "止损触发" in line for line in lines)
    assert fired == {"sz002708:below:29.42"}


def test_main_reports_missing_watchlist_to_stderr(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(wp, "is_trading_time", lambda _now: True)

    rc = wp.main(["--watchlist", str(tmp_path / "missing.json")])

    assert rc == 1
    assert "不存在" in capsys.readouterr().err


def test_main_uses_watchlist_file_rules(tmp_path, monkeypatch, capsys):
    path = _write(
        tmp_path / "watchlist.json",
        {
            "watchlist": [
                {
                    "symbol": "sz002708",
                    "name": "光洋股份",
                    "rules": [["above", 30.97, "买点触发", 1.5]],
                }
            ]
        },
    )
    monkeypatch.setattr(wp, "is_trading_time", lambda _now: True)
    monkeypatch.setattr(wp, "STATE_FILE", tmp_path / "watch_state.json")
    monkeypatch.setattr(
        wp,
        "fetch_quotes",
        lambda symbols: [
            {"symbol": "sz002708", "price": 31.5, "change_pct": 3.0, "volume_ratio": 1.8}
        ],
    )

    rc = wp.main(["--watchlist", str(path)])
    out = capsys.readouterr().out

    assert rc == 0
    assert "ALERT" in out
    assert "买点触发" in out
