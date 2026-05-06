"""
MovingAverageCross — simple dual MA crossover strategy.

This file serves as a reference example showing how to implement a strategy
for the Trading Backtester. It is completely independent of the live-trading
framework.

Signal logic:
    BUY  when fast MA crosses ABOVE slow MA
    SELL when fast MA crosses BELOW slow MA
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import pandas as pd

from strategy.strategy_base import StrategyBase


class MovingAverageCross(StrategyBase):
    """
    Dual moving-average crossover strategy.

    Parameters:
        fast (int): Period of the fast MA. Default 10.
        slow (int): Period of the slow MA. Default 50.
        size (float): Position size (lots/units). Default 1.0.
        sl_pct (float): Stop-loss as % of entry price (0 = no SL). Default 0.
        tp_pct (float): Take-profit as % of entry price (0 = no TP). Default 0.
    """

    def __init__(
        self,
        fast: int = 10,
        slow: int = 50,
        size: float = 1.0,
        sl_pct: float = 0.0,
        tp_pct: float = 0.0,
    ) -> None:
        super().__init__(fast=fast, slow=slow, size=size, sl_pct=sl_pct, tp_pct=tp_pct)
        self.fast = fast
        self.slow = slow
        self.size = size
        self.sl_pct = sl_pct
        self.tp_pct = tp_pct

        # Cached MA columns (computed in on_start for efficiency)
        self._fast_col = f"ma_fast_{fast}"
        self._slow_col = f"ma_slow_{slow}"

    def on_start(self, data: pd.DataFrame) -> None:
        """Pre-compute moving averages on the full dataset."""
        data[self._fast_col] = data["close"].rolling(self.fast).mean()
        data[self._slow_col] = data["close"].rolling(self.slow).mean()

    def on_bar(
        self,
        data: pd.DataFrame,
        index: int,
        portfolio: Any,
    ) -> Optional[Dict[str, Any]]:
        # Need at least (slow + 1) bars for a crossover
        if index < self.slow:
            return None

        fast_now = data[self._fast_col].iloc[index]
        slow_now = data[self._slow_col].iloc[index]
        fast_prev = data[self._fast_col].iloc[index - 1]
        slow_prev = data[self._slow_col].iloc[index - 1]

        if pd.isna(fast_now) or pd.isna(slow_now):
            return None

        entry_price = float(data["close"].iloc[index])

        # Bullish crossover
        if fast_prev <= slow_prev and fast_now > slow_now:
            sl = entry_price * (1 - self.sl_pct / 100) if self.sl_pct else None
            tp = entry_price * (1 + self.tp_pct / 100) if self.tp_pct else None
            return {
                "action": "buy",
                "size": self.size,
                "sl": sl,
                "tp": tp,
                "close_before_open": True,
                "max_positions": 1,
            }

        # Bearish crossover
        if fast_prev >= slow_prev and fast_now < slow_now:
            sl = entry_price * (1 + self.sl_pct / 100) if self.sl_pct else None
            tp = entry_price * (1 - self.tp_pct / 100) if self.tp_pct else None
            return {
                "action": "sell",
                "size": self.size,
                "sl": sl,
                "tp": tp,
                "close_before_open": True,
                "max_positions": 1,
            }

        return None
