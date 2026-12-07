"""拉取外盘指数日线（美股三大 + 日韩台），缓存到 data/ashare/backtest/global_bars/。

数据源：新浪财经（免费无 key），与实盘 ashare-global-signal 技能同源。
美股 index_us_stock_sina 覆盖 2004 起；日韩台 index_global_hist_sina 约 1000 根
（2022 起），均覆盖回测窗口（2023-12 起）。

用法：
    python3 scripts/ashare/backtest/fetch_global.py
"""

from __future__ import annotations

import sys
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[3] / "data" / "ashare" / "backtest" / "global_bars"

US = [("DJI", ".DJI"), ("SPX", ".INX"), ("IXIC", ".IXIC")]
ASIA = [("NKY", "日经225指数"), ("KOSPI", "首尔综合指数"), ("TWJQ", "中国台湾加权指数")]


def main() -> int:
    try:
        import akshare as ak
    except ImportError:
        print(
            "错误: 缺少依赖 akshare。安装: pip install akshare（见 scripts/ashare/requirements.txt）",
            file=sys.stderr,
        )
        return 2
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    saved = []
    for file, key in US:
        df = ak.index_us_stock_sina(symbol=key)
        df.to_csv(OUT_DIR / f"{file}.csv", index=False)
        saved.append(f"{file}({len(df)}行)")
    for file, key in ASIA:
        df = ak.index_global_hist_sina(symbol=key)
        df.to_csv(OUT_DIR / f"{file}.csv", index=False)
        saved.append(f"{file}({len(df)}行)")
    print("已保存:", ", ".join(saved))
    return 0


if __name__ == "__main__":
    sys.exit(main())
