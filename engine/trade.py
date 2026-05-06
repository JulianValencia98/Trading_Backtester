"""
Trade — dataclass representing a completed backtest trade.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Trade:
    entry_time: datetime
    exit_time: datetime
    symbol: str
    direction: str          # 'buy' or 'sell'
    entry_price: float
    exit_price: float
    size: float             # lots / units
    sl: Optional[float]
    tp: Optional[float]
    pnl: float              # net P&L in account currency
    pnl_pct: float          # P&L as % of equity at entry
    commission: float
    exit_reason: str        # 'sl', 'tp', 'signal', 'end_of_data'
    tags: dict = field(default_factory=dict)  # custom metadata from strategy

    @property
    def is_winner(self) -> bool:
        return self.pnl > 0

    @property
    def duration_minutes(self) -> float:
        delta = self.exit_time - self.entry_time
        return delta.total_seconds() / 60
