"""
GridSearch — exhaustive parameter optimization for backtesting strategies.

Tries every combination of the provided parameter grids and ranks results
by a chosen metric (default: sharpe_ratio).
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Type

import pandas as pd

from engine.backtester import Backtester, BacktestResult
from strategy.strategy_base import StrategyBase


@dataclass
class GridSearchResult:
    params: Dict[str, Any]
    result: BacktestResult
    score: float


class GridSearch:
    """
    Exhaustive grid search over strategy parameters.

    Usage:
        gs = GridSearch(
            strategy_class=MyCross,
            param_grid={"fast": [5, 10, 20], "slow": [50, 100, 200]},
            metric="sharpe_ratio",
            initial_capital=10_000,
            commission=0.0001,
        )
        best, all_results = gs.run(data, symbol="EURUSD", timeframe="H1")
        print(best.params, best.score)
    """

    def __init__(
        self,
        strategy_class: Type[StrategyBase],
        param_grid: Dict[str, List[Any]],
        metric: str = "sharpe_ratio",
        initial_capital: float = 10_000.0,
        commission: float = 0.0001,
        verbose: bool = True,
    ) -> None:
        self.strategy_class = strategy_class
        self.param_grid = param_grid
        self.metric = metric
        self.initial_capital = initial_capital
        self.commission = commission
        self.verbose = verbose

    def run(
        self,
        data: pd.DataFrame,
        symbol: str = "UNKNOWN",
        timeframe: str = "UNKNOWN",
    ) -> tuple[Optional[GridSearchResult], List[GridSearchResult]]:
        """
        Run the grid search.

        Returns:
            (best_result, all_results) — sorted by metric descending.
        """
        keys = list(self.param_grid.keys())
        values = list(self.param_grid.values())
        combos = list(itertools.product(*values))
        total = len(combos)

        if self.verbose:
            print(f"[GridSearch] {self.strategy_class.__name__} — {total} combinations")

        bt = Backtester(self.initial_capital, self.commission)
        all_results: List[GridSearchResult] = []

        for idx, combo in enumerate(combos, 1):
            params = dict(zip(keys, combo))
            strategy = self.strategy_class(**params)
            result = bt.run(strategy, data, symbol=symbol, timeframe=timeframe)
            score = result.metrics.get(self.metric, 0.0)
            all_results.append(GridSearchResult(params=params, result=result, score=score))

            if self.verbose:
                print(f"  [{idx}/{total}] {params} → {self.metric}={score:.4f}")

        all_results.sort(key=lambda r: r.score, reverse=True)
        best = all_results[0] if all_results else None

        if self.verbose and best:
            print(f"\n[GridSearch] Best params: {best.params}  score={best.score:.4f}")

        return best, all_results

    def results_to_dataframe(self, all_results: List[GridSearchResult]) -> pd.DataFrame:
        """Convert grid search results to a ranked DataFrame."""
        rows = []
        for gr in all_results:
            row = dict(gr.params)
            row.update(gr.result.metrics)
            row["score"] = gr.score
            rows.append(row)
        return pd.DataFrame(rows).sort_values("score", ascending=False).reset_index(drop=True)
