"""
performance.py — compute standard backtest performance metrics.
"""
from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from engine.trade import Trade


def compute_metrics(
    trades: List[Trade],
    equity_curve: pd.Series,
    initial_capital: float,
) -> Dict[str, Any]:
    """
    Compute a comprehensive set of performance metrics.

    Returns:
        dict with all metrics. Values are floats unless stated otherwise.
    """
    m: Dict[str, Any] = {}

    if not trades:
        return {
            "total_trades": 0,
            "win_rate": 0.0,
            "total_return_pct": 0.0,
            "profit_factor": 0.0,
            "sharpe_ratio": 0.0,
            "sortino_ratio": 0.0,
            "max_drawdown_pct": 0.0,
            "avg_win": 0.0,
            "avg_loss": 0.0,
            "avg_rrr": 0.0,
            "expectancy": 0.0,
            "largest_win": 0.0,
            "largest_loss": 0.0,
            "avg_duration_min": 0.0,
            "calmar_ratio": 0.0,
        }

    pnls = np.array([t.pnl for t in trades])
    winners = pnls[pnls > 0]
    losers = pnls[pnls <= 0]

    # --- Basic counts ---
    m["total_trades"] = len(trades)
    m["winning_trades"] = len(winners)
    m["losing_trades"] = len(losers)
    m["win_rate"] = len(winners) / len(trades) if trades else 0.0

    # --- P&L ---
    m["net_pnl"] = float(pnls.sum())
    m["total_return_pct"] = m["net_pnl"] / initial_capital * 100
    m["avg_win"] = float(winners.mean()) if len(winners) else 0.0
    m["avg_loss"] = float(losers.mean()) if len(losers) else 0.0
    m["largest_win"] = float(winners.max()) if len(winners) else 0.0
    m["largest_loss"] = float(losers.min()) if len(losers) else 0.0

    # --- Profit factor ---
    gross_profit = winners.sum() if len(winners) else 0.0
    gross_loss = abs(losers.sum()) if len(losers) else 0.0
    m["profit_factor"] = gross_profit / gross_loss if gross_loss != 0 else float("inf")

    # --- Expectancy (per trade, in account currency) ---
    m["expectancy"] = float(pnls.mean())

    # --- Average reward:risk ratio ---
    rrr_list = []
    for t in trades:
        if t.sl is not None and t.tp is not None and t.sl != t.entry_price:
            risk = abs(t.entry_price - t.sl)
            reward = abs(t.tp - t.entry_price)
            rrr_list.append(reward / risk)
    m["avg_rrr"] = float(np.mean(rrr_list)) if rrr_list else 0.0

    # --- Duration ---
    durations = [t.duration_minutes for t in trades]
    m["avg_duration_min"] = float(np.mean(durations)) if durations else 0.0

    # --- Equity-curve based metrics ---
    if len(equity_curve) > 1:
        returns = equity_curve.pct_change().dropna()

        # Sharpe (annualised, assuming daily bars — caller can adjust)
        ann_factor = np.sqrt(252)
        if returns.std() != 0:
            m["sharpe_ratio"] = float((returns.mean() / returns.std()) * ann_factor)
        else:
            m["sharpe_ratio"] = 0.0

        # Sortino
        downside = returns[returns < 0]
        downside_std = downside.std() if len(downside) > 1 else 0.0
        if downside_std != 0:
            m["sortino_ratio"] = float((returns.mean() / downside_std) * ann_factor)
        else:
            m["sortino_ratio"] = 0.0

        # Max Drawdown
        roll_max = equity_curve.cummax()
        drawdown = (equity_curve - roll_max) / roll_max
        m["max_drawdown_pct"] = float(drawdown.min() * 100)

        # Calmar ratio
        annual_return = m["total_return_pct"] / 100
        max_dd = abs(m["max_drawdown_pct"] / 100)
        m["calmar_ratio"] = annual_return / max_dd if max_dd != 0 else 0.0

    else:
        m["sharpe_ratio"] = 0.0
        m["sortino_ratio"] = 0.0
        m["max_drawdown_pct"] = 0.0
        m["calmar_ratio"] = 0.0

    return m
