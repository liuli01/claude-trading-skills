"""数据模型与常量：指数配置、派发日记录、指数结果、闸门结果。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class IndexConfig:
    """跟踪指数配置。ftd_gain_pct 为该指数 FTD 跟进日的最小单日涨幅（百分数）。"""

    symbol: str  # 腾讯格式，如 sh000001
    name: str  # 中文名
    ftd_gain_pct: float  # FTD 最小涨幅 %，分指数阈值（用户确认：1.0/1.5/2.0）
    role: str  # "broad"（主板）| "growth"（成长）


INDICES: list[IndexConfig] = [
    IndexConfig("sh000001", "上证指数", 1.0, "broad"),
    IndexConfig("sz399006", "创业板指", 1.5, "growth"),
    IndexConfig("sh000688", "科创50", 2.0, "growth"),
]


@dataclass
class DDRecord:
    """一条派发日记录。"""

    date: str
    close: float
    pct_change: float
    volume: float
    prev_volume: float
    age_sessions: int = 0
    status: str = "active"  # active | expired | invalidated
    removal_reason: str | None = None


@dataclass
class IndexResult:
    """单指数分析结果。"""

    symbol: str
    name: str
    latest_date: str
    close: float
    d5: int
    d15: int
    d25: int
    below_ma50: bool | None  # None = 数据不足无法计算
    risk_level: str  # NORMAL | CAUTION | HIGH | SEVERE
    ftd_state: str  # 见 ftd_tracker.MarketState
    ftd_detail: dict = field(default_factory=dict)
    dd_records: list[DDRecord] = field(default_factory=list)
    data_error: str | None = None
    momentum: dict = field(default_factory=lambda: {"up_streak": 0, "down_streak": 0, "deviation_pct": None})
    amp_ratio: float | None = None  # 当日振幅/前5日均（波动率聚集，None=数据不足）


@dataclass
class GateResult:
    """总闸门结果。"""

    date: str
    level: str  # NORMAL | CAUTION | HIGH | SEVERE
    position_cap_pct: int  # 新仓上限建议 %
    index_results: list[IndexResult]
    notes: list[str] = field(default_factory=list)
