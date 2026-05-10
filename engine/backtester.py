"""
Backtester — core simulation engine.

Iterates bar-by-bar over a DataFrame, calls the strategy, manages positions,
and returns a BacktestResult.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Type

import pandas as pd

from engine.portfolio import Portfolio
from engine.trade import Trade
from strategy.strategy_base import StrategyBase


@dataclass
class BacktestResult:
    strategy_name: str
    symbol: str
    timeframe: str
    start: datetime
    end: datetime
    initial_capital: float
    final_equity: float
    trades: List[Trade] = field(default_factory=list)
    equity_curve: pd.Series = field(default_factory=pd.Series)
    metrics: Dict[str, Any] = field(default_factory=dict)
    params: Dict[str, Any] = field(default_factory=dict)
    data: pd.DataFrame = field(default_factory=pd.DataFrame)

    @property
    def total_return(self) -> float:
        return (self.final_equity - self.initial_capital) / self.initial_capital


class Backtester:
    """
    Bar-by-bar backtesting engine. Fully independent of the live-trading framework.

    Usage:
        bt = Backtester(initial_capital=10_000, commission=0.0001)
        result = bt.run(MyStrategy, data, symbol="EURUSD", timeframe="H1")
    """

    def __init__(
        self,
        initial_capital: float = 10_000.0,
        commission: float = 0.0001,
    ) -> None:
        self.initial_capital = initial_capital
        self.commission = commission

    def run(
        self,
        strategy: StrategyBase,
        data: pd.DataFrame,
        symbol: str = "UNKNOWN",
        timeframe: str = "UNKNOWN",
    ) -> BacktestResult:
        """
        Execute a backtest.

        Args:
            strategy: An instantiated StrategyBase subclass (already configured with params).
            data: OHLCV DataFrame with DatetimeIndex and columns: open, high, low, close.
            symbol: Instrument name (for reporting only).
            timeframe: Timeframe string (for reporting only).

        Returns:
            BacktestResult with all trade data, equity curve, and metrics.
        """
        data = data.copy()
        data.columns = [c.lower() for c in data.columns]

        portfolio = Portfolio(self.initial_capital, self.commission)
        strategy.on_start(data)

        for i in range(len(data)):
            row = data.iloc[i]
            current_time = data.index[i]
            current_price = float(row["close"])
            high = float(row["high"])
            low = float(row["low"])

            # 1. Check SL/TP on open positions
            for pos in list(portfolio.open_positions):
                portfolio.check_sl_tp(pos, high, low, current_time)

            # 2. Ask strategy for signal
            signal = strategy.on_bar(data, i, portfolio)

            # 3. Process signal
            if signal is not None:
                action = signal.get("action")  # 'buy', 'sell', 'close_all', 'hold'

                if action == "close_all":
                    portfolio.close_all(current_time, current_price)

                elif action in ("buy", "sell"):
                    # Close existing if strategy requests it
                    if signal.get("close_before_open", True):
                        portfolio.close_all(current_time, current_price)

                    max_pos = signal.get("max_positions", 1)
                    if len(portfolio.open_positions) < max_pos:
                        size = signal.get("size", 1.0)
                        sl = signal.get("sl")
                        tp = signal.get("tp")
                        tags = signal.get("tags", {})
                        portfolio.open_position(
                            time=current_time,
                            symbol=symbol,
                            direction=action,
                            price=current_price,
                            size=size,
                            sl=sl,
                            tp=tp,
                            tags=tags,
                        )

            # 4. Snapshot equity
            portfolio.snapshot_equity(current_time)

        # 5. Close any remaining positions at last bar
        if portfolio.open_positions:
            last_time = data.index[-1]
            last_price = float(data["close"].iloc[-1])
            portfolio.close_all(last_time, last_price)

        strategy.on_end(portfolio.trades)

        # Build result
        from metrics.performance import compute_metrics
        equity_series = portfolio.equity_series()
        metrics = compute_metrics(portfolio.trades, equity_series, self.initial_capital)

        return BacktestResult(
            strategy_name=strategy.__class__.__name__,
            symbol=symbol,
            timeframe=timeframe,
            start=data.index[0].to_pydatetime(),
            end=data.index[-1].to_pydatetime(),
            initial_capital=self.initial_capital,
            final_equity=portfolio.equity,
            trades=portfolio.trades,
            equity_curve=equity_series,
            metrics=metrics,
            params=strategy.params,
            data=data,
        )
