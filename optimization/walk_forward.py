"""
WalkForward — walk-forward optimization / out-of-sample validation.

Splits the data into sequential in-sample (IS) / out-of-sample (OOS) windows,
optimizes parameters on IS data with GridSearch, then validates on OOS data.

This prevents overfitting and gives a realistic estimate of live performance.

Terminology:
    - Window  : one IS + OOS pair
    - IS      : in-sample period (training)
    - OOS     : out-of-sample period (testing)
    - Anchored: IS always starts from the beginning (expanding window)
    - Rolling : IS window slides forward (rolling window)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Type

import pandas as pd

from engine.backtester import Backtester, BacktestResult
from optimization.grid_search import GridSearch, GridSearchResult
from strategy.strategy_base import StrategyBase
from metrics.performance import compute_metrics


@dataclass
class WFWindow:
    window_index: int
    is_start: Any
    is_end: Any
    oos_start: Any
    oos_end: Any
    best_params: Dict[str, Any]
    is_result: BacktestResult
    oos_result: BacktestResult
    is_score: float
    oos_score: float


@dataclass
class WalkForwardResult:
    strategy_name: str
    symbol: str
    timeframe: str
    metric: str
    windows: List[WFWindow] = field(default_factory=list)
    combined_oos_metrics: Dict[str, Any] = field(default_factory=dict)

    def summary_dataframe(self) -> pd.DataFrame:
        rows = []
        for w in self.windows:
            row = {
                "window": w.window_index,
                "is_start": w.is_start,
                "is_end": w.is_end,
                "oos_start": w.oos_start,
                "oos_end": w.oos_end,
                f"is_{w.__class__.__name__}_score": w.is_score,
                f"oos_score": w.oos_score,
            }
            row.update({f"param_{k}": v for k, v in w.best_params.items()})
            rows.append(row)
        return pd.DataFrame(rows)


class WalkForward:
    """
    Walk-forward analysis.

    Usage:
        wf = WalkForward(
            strategy_class=MyCross,
            param_grid={"fast": [5, 10, 20], "slow": [50, 100]},
            is_periods=500,
            oos_periods=100,
            step=100,
            anchored=False,          # rolling window
            metric="sharpe_ratio",
            initial_capital=10_000,
            commission=0.0001,
        )
        wf_result = wf.run(data, symbol="EURUSD", timeframe="H1")
        print(wf_result.combined_oos_metrics)
    """

    def __init__(
        self,
        strategy_class: Type[StrategyBase],
        param_grid: Dict[str, List[Any]],
        is_periods: int = 500,
        oos_periods: int = 100,
        step: Optional[int] = None,
        anchored: bool = False,
        metric: str = "sharpe_ratio",
        initial_capital: float = 10_000.0,
        commission: float = 0.0001,
        verbose: bool = True,
    ) -> None:
        self.strategy_class = strategy_class
        self.param_grid = param_grid
        self.is_periods = is_periods
        self.oos_periods = oos_periods
        self.step = step or oos_periods  # by default step = OOS size
        self.anchored = anchored
        self.metric = metric
        self.initial_capital = initial_capital
        self.commission = commission
        self.verbose = verbose

    def _make_windows(self, n: int) -> List[tuple[int, int, int, int]]:
        """Generate (is_start, is_end, oos_start, oos_end) index tuples."""
        windows = []
        oos_start = self.is_periods
        while oos_start + self.oos_periods <= n:
            is_start = 0 if self.anchored else oos_start - self.is_periods
            is_end = oos_start
            oos_end = min(oos_start + self.oos_periods, n)
            windows.append((is_start, is_end, oos_start, oos_end))
            oos_start += self.step
        return windows

    def run(
        self,
        data: pd.DataFrame,
        symbol: str = "UNKNOWN",
        timeframe: str = "UNKNOWN",
    ) -> WalkForwardResult:
        windows_idx = self._make_windows(len(data))

        if not windows_idx:
            raise ValueError(
                f"Not enough data for walk-forward. Need at least "
                f"{self.is_periods + self.oos_periods} bars, got {len(data)}."
            )

        if self.verbose:
            print(f"[WalkForward] {self.strategy_class.__name__} — {len(windows_idx)} windows")

        bt = Backtester(self.initial_capital, self.commission)
        wf_result = WalkForwardResult(
            strategy_name=self.strategy_class.__name__,
            symbol=symbol,
            timeframe=timeframe,
            metric=self.metric,
        )

        all_oos_trades = []
        all_oos_equity = []

        for w_idx, (is_s, is_e, oos_s, oos_e) in enumerate(windows_idx, 1):
            is_data = data.iloc[is_s:is_e].copy()
            oos_data = data.iloc[oos_s:oos_e].copy()

            if self.verbose:
                print(f"\n  Window {w_idx}/{len(windows_idx)}: "
                      f"IS [{is_s}:{is_e}] OOS [{oos_s}:{oos_e}]")

            # Optimize on IS
            gs = GridSearch(
                strategy_class=self.strategy_class,
                param_grid=self.param_grid,
                metric=self.metric,
                initial_capital=self.initial_capital,
                commission=self.commission,
                verbose=self.verbose,
            )
            best_gs, _ = gs.run(is_data, symbol=symbol, timeframe=timeframe)
            best_params = best_gs.params if best_gs else {}
            is_result = best_gs.result if best_gs else None
            is_score = best_gs.score if best_gs else 0.0

            # Validate on OOS
            oos_strategy = self.strategy_class(**best_params)
            oos_result = bt.run(oos_strategy, oos_data, symbol=symbol, timeframe=timeframe)
            oos_score = oos_result.metrics.get(self.metric, 0.0)

            all_oos_trades.extend(oos_result.trades)
            all_oos_equity.append(oos_result.equity_curve)

            wf_result.windows.append(WFWindow(
                window_index=w_idx,
                is_start=data.index[is_s],
                is_end=data.index[is_e - 1],
                oos_start=data.index[oos_s],
                oos_end=data.index[oos_e - 1],
                best_params=best_params,
                is_result=is_result,
                oos_result=oos_result,
                is_score=is_score,
                oos_score=oos_score,
            ))

            if self.verbose:
                print(f"  Best params: {best_params}")
                print(f"  IS {self.metric}={is_score:.4f} | OOS {self.metric}={oos_score:.4f}")

        # Combined OOS metrics
        if all_oos_equity:
            combined_equity = pd.concat(all_oos_equity)
            wf_result.combined_oos_metrics = compute_metrics(
                all_oos_trades, combined_equity, self.initial_capital
            )

        if self.verbose:
            print(f"\n[WalkForward] Combined OOS metrics:")
            for k, v in wf_result.combined_oos_metrics.items():
                print(f"  {k}: {v:.4f}" if isinstance(v, float) else f"  {k}: {v}")

        return wf_result
