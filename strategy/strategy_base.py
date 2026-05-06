"""
StrategyBase — abstract base class for all backtesting strategies.

This is completely independent from the live-trading framework.
Strategies return a signal dict from on_bar() instead of interacting with MT5.

Signal format returned by on_bar():
    {
        "action": "buy" | "sell" | "close_all" | "hold",
        "size": 1.0,                   # position size (lots/units)
        "sl": 1.0850,                  # stop-loss price  (optional, None = no SL)
        "tp": 1.0950,                  # take-profit price (optional, None = no TP)
        "close_before_open": True,     # close existing positions before opening new
        "max_positions": 1,            # max simultaneous open positions
        "tags": {},                    # any extra metadata to attach to the trade
    }

Returning None or {"action": "hold"} means do nothing.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import pandas as pd


class StrategyBase(ABC):
    """
    Abstract base for backtesting strategies.

    Override on_bar() — it is called on every bar.
    Optionally override on_start() and on_end() for setup/teardown.

    The `params` dict is automatically populated when you pass keyword arguments
    to __init__, making it easy to run optimizations.

    Example:
        class MyCross(StrategyBase):
            def __init__(self, fast=10, slow=50):
                super().__init__(fast=fast, slow=slow)
                self.fast = fast
                self.slow = slow

            def on_bar(self, data, i, portfolio):
                if i < self.slow:
                    return None
                fast_ma = data["close"].iloc[i - self.fast:i].mean()
                slow_ma = data["close"].iloc[i - self.slow:i].mean()
                if fast_ma > slow_ma:
                    return {"action": "buy", "size": 1.0}
                elif fast_ma < slow_ma:
                    return {"action": "sell", "size": 1.0}
                return None
    """

    def __init__(self, **params: Any) -> None:
        self.params: Dict[str, Any] = params

    # ------------------------------------------------------------------ #
    #  Lifecycle hooks                                                     #
    # ------------------------------------------------------------------ #

    def on_start(self, data: pd.DataFrame) -> None:
        """Called once before the backtest loop starts. Override for pre-computation."""
        pass

    @abstractmethod
    def on_bar(
        self,
        data: pd.DataFrame,
        index: int,
        portfolio: Any,
    ) -> Optional[Dict[str, Any]]:
        """
        Called on every bar. Must return a signal dict or None.

        Args:
            data: Full OHLCV DataFrame (use data.iloc[:index+1] for look-ahead protection).
            index: Current bar index (0-based).
            portfolio: Current Portfolio object (read-only recommended).

        Returns:
            Signal dict or None.
        """
        raise NotImplementedError

    def on_end(self, trades: List[Any]) -> None:
        """Called once after the backtest loop ends. Override for post-processing."""
        pass
