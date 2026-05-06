"""
Portfolio — tracks equity, open positions, and the full trade history during backtest.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List
import pandas as pd

from engine.trade import Trade


@dataclass
class OpenPosition:
    entry_time: datetime
    symbol: str
    direction: str
    entry_price: float
    size: float
    sl: Optional[float]
    tp: Optional[float]
    equity_at_entry: float
    tags: dict = field(default_factory=dict)


class Portfolio:
    """
    Tracks account state and open positions during the backtest simulation.
    """

    def __init__(self, initial_capital: float, commission: float = 0.0) -> None:
        self.initial_capital = initial_capital
        self.commission = commission       # fractional, e.g. 0.0001 = 1 pip per unit
        self.equity = initial_capital
        self.open_positions: List[OpenPosition] = []
        self.trades: List[Trade] = []
        self.equity_curve: List[float] = [initial_capital]
        self.equity_timestamps: List[datetime] = []

    # ------------------------------------------------------------------ #
    #  Position management                                                 #
    # ------------------------------------------------------------------ #

    def open_position(
        self,
        time: datetime,
        symbol: str,
        direction: str,
        price: float,
        size: float,
        sl: Optional[float] = None,
        tp: Optional[float] = None,
        tags: Optional[dict] = None,
    ) -> None:
        commission_cost = price * size * self.commission
        self.equity -= commission_cost
        self.open_positions.append(OpenPosition(
            entry_time=time,
            symbol=symbol,
            direction=direction,
            entry_price=price,
            size=size,
            sl=sl,
            tp=tp,
            equity_at_entry=self.equity,
            tags=tags or {},
        ))

    def close_position(
        self,
        position: OpenPosition,
        exit_time: datetime,
        exit_price: float,
        exit_reason: str,
    ) -> Trade:
        if position.direction == "buy":
            raw_pnl = (exit_price - position.entry_price) * position.size
        else:
            raw_pnl = (position.entry_price - exit_price) * position.size

        commission_cost = exit_price * position.size * self.commission
        net_pnl = raw_pnl - commission_cost
        pnl_pct = net_pnl / position.equity_at_entry if position.equity_at_entry != 0 else 0.0

        self.equity += net_pnl
        self.open_positions.remove(position)

        trade = Trade(
            entry_time=position.entry_time,
            exit_time=exit_time,
            symbol=position.symbol,
            direction=position.direction,
            entry_price=position.entry_price,
            exit_price=exit_price,
            size=position.size,
            sl=position.sl,
            tp=position.tp,
            pnl=net_pnl,
            pnl_pct=pnl_pct,
            commission=commission_cost,
            exit_reason=exit_reason,
            tags=position.tags,
        )
        self.trades.append(trade)
        return trade

    def close_all(self, exit_time: datetime, exit_price: float) -> None:
        for pos in list(self.open_positions):
            self.close_position(pos, exit_time, exit_price, "end_of_data")

    def check_sl_tp(self, position: OpenPosition, high: float, low: float,
                    time: datetime) -> Optional[Trade]:
        """Check if SL or TP was hit on this bar. Returns closed Trade or None."""
        if position.direction == "buy":
            if position.sl is not None and low <= position.sl:
                return self.close_position(position, time, position.sl, "sl")
            if position.tp is not None and high >= position.tp:
                return self.close_position(position, time, position.tp, "tp")
        else:
            if position.sl is not None and high >= position.sl:
                return self.close_position(position, time, position.sl, "sl")
            if position.tp is not None and low <= position.tp:
                return self.close_position(position, time, position.tp, "tp")
        return None

    def snapshot_equity(self, time: datetime) -> None:
        self.equity_curve.append(self.equity)
        self.equity_timestamps.append(time)

    def equity_series(self) -> pd.Series:
        if self.equity_timestamps:
            return pd.Series(self.equity_curve[1:], index=self.equity_timestamps, name="equity")
        return pd.Series(self.equity_curve, name="equity")
