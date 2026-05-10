"""
charts.py — matplotlib/plotly visualizations for backtest results.
"""
from __future__ import annotations

from typing import List, Optional

import pandas as pd

from engine.backtester import BacktestResult
from engine.trade import Trade


def _ensure_matplotlib():
    try:
        import matplotlib.pyplot as plt
        return plt
    except ImportError:
        raise ImportError("matplotlib not installed. Run: pip install matplotlib")


def plot_equity_curve(result: BacktestResult, show: bool = True, save_path: Optional[str] = None):
    """Plot the equity curve."""
    plt = _ensure_matplotlib()
    fig, ax = plt.subplots(figsize=(12, 5))

    eq = result.equity_curve
    ax.plot(eq.index, eq.values, color="#2196F3", linewidth=1.5, label="Equity")
    ax.axhline(result.initial_capital, color="gray", linestyle="--", linewidth=0.8, label="Initial capital")
    ax.fill_between(eq.index, result.initial_capital, eq.values,
                    where=(eq.values >= result.initial_capital), alpha=0.15, color="#4CAF50")
    ax.fill_between(eq.index, result.initial_capital, eq.values,
                    where=(eq.values < result.initial_capital), alpha=0.15, color="#F44336")

    ax.set_title(f"Equity Curve — {result.strategy_name} ({result.symbol} {result.timeframe})")
    ax.set_xlabel("Date")
    ax.set_ylabel("Equity ($)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150)
    if show:
        plt.show()
    return fig


def plot_drawdown(result: BacktestResult, show: bool = True, save_path: Optional[str] = None):
    """Plot the drawdown curve."""
    plt = _ensure_matplotlib()
    eq = result.equity_curve
    roll_max = eq.cummax()
    drawdown = (eq - roll_max) / roll_max * 100

    fig, ax = plt.subplots(figsize=(12, 4))
    ax.fill_between(drawdown.index, drawdown.values, 0, color="#F44336", alpha=0.5)
    ax.plot(drawdown.index, drawdown.values, color="#F44336", linewidth=0.8)
    ax.set_title(f"Drawdown — {result.strategy_name} ({result.symbol} {result.timeframe})")
    ax.set_xlabel("Date")
    ax.set_ylabel("Drawdown (%)")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150)
    if show:
        plt.show()
    return fig


def plot_trade_distribution(result: BacktestResult, show: bool = True, save_path: Optional[str] = None):
    """Plot P&L distribution histogram."""
    plt = _ensure_matplotlib()

    if not result.trades:
        print("[charts] No trades to plot.")
        return None

    pnls = [t.pnl for t in result.trades]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4))

    # Histogram
    ax = axes[0]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]
    ax.hist(wins, bins=20, color="#4CAF50", alpha=0.7, label=f"Winners ({len(wins)})")
    ax.hist(losses, bins=20, color="#F44336", alpha=0.7, label=f"Losers ({len(losses)})")
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_title("P&L Distribution")
    ax.set_xlabel("P&L ($)")
    ax.set_ylabel("Count")
    ax.legend()
    ax.grid(True, alpha=0.3)

    # Cumulative P&L
    ax2 = axes[1]
    cum_pnl = pd.Series(pnls).cumsum()
    colors = ["#4CAF50" if v > 0 else "#F44336" for v in cum_pnl]
    ax2.bar(range(len(cum_pnl)), cum_pnl, color=colors, alpha=0.7)
    ax2.set_title("Cumulative P&L per Trade")
    ax2.set_xlabel("Trade #")
    ax2.set_ylabel("Cumulative P&L ($)")
    ax2.grid(True, alpha=0.3)

    fig.suptitle(f"{result.strategy_name} — Trade Analysis", fontsize=13)
    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150)
    if show:
        plt.show()
    return fig


def show_all(result: BacktestResult, save_dir: Optional[str] = None) -> None:
    """Show equity curve, drawdown, and trade distribution in sequence."""
    plt = _ensure_matplotlib()

    kwargs_equity = {}
    kwargs_dd = {}
    kwargs_dist = {}

    if save_dir:
        import os
        name = f"{result.strategy_name}_{result.symbol}_{result.timeframe}"
        kwargs_equity["save_path"] = os.path.join(save_dir, f"{name}_equity.png")
        kwargs_dd["save_path"] = os.path.join(save_dir, f"{name}_drawdown.png")
        kwargs_dist["save_path"] = os.path.join(save_dir, f"{name}_trades.png")

    plot_equity_curve(result, show=False, **kwargs_equity)
    plot_drawdown(result, show=False, **kwargs_dd)
    plot_trade_distribution(result, show=False, **kwargs_dist)
    plt.show()


def plot_price_vs_equity(result: BacktestResult, show: bool = True, save_path: Optional[str] = None):
    """
    Gráfico doble: precio del instrumento con marcadores de trades (arriba)
    y curva de equity de la cuenta (abajo).
    """
    plt = _ensure_matplotlib()

    if result.data is None or result.data.empty:
        return None

    data = result.data
    eq = result.equity_curve

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(14, 8),
        sharex=True,
        gridspec_kw={"height_ratios": [2, 1]},
    )

    # ── Panel superior: precio de cierre ──────────────────────────────────────
    ax1.plot(data.index, data["close"], color="#546E7A", linewidth=1.0, label="Close price")
    ax1.set_ylabel("Price")
    ax1.set_title(
        f"Price vs Equity — {result.strategy_name}  ({result.symbol} {result.timeframe})",
        fontsize=13,
    )
    ax1.grid(True, alpha=0.25)

    # Marcadores de entradas y salidas
    for t in result.trades:
        entry_time = t.entry_time
        exit_time  = t.exit_time
        if t.direction == "buy":
            ax1.scatter(entry_time, t.entry_price, marker="^", color="#43A047", s=60, zorder=5)
            ax1.scatter(exit_time,  t.exit_price,  marker="x", color="#E53935" if not t.is_winner else "#43A047", s=50, zorder=5)
        else:
            ax1.scatter(entry_time, t.entry_price, marker="v", color="#E53935", s=60, zorder=5)
            ax1.scatter(exit_time,  t.exit_price,  marker="x", color="#43A047" if not t.is_winner else "#E53935", s=50, zorder=5)

    # Leyenda manual
    from matplotlib.lines import Line2D
    legend_elems = [
        Line2D([0], [0], marker="^", color="w", markerfacecolor="#43A047", markersize=9, label="BUY entry"),
        Line2D([0], [0], marker="v", color="w", markerfacecolor="#E53935", markersize=9, label="SELL entry"),
        Line2D([0], [0], marker="x", color="#43A047", markersize=9, label="Exit (win)"),
        Line2D([0], [0], marker="x", color="#E53935", markersize=9, label="Exit (loss)"),
    ]
    ax1.legend(handles=legend_elems, loc="upper left", fontsize=8)

    # ── Panel inferior: equity ────────────────────────────────────────────────
    ax2.plot(eq.index, eq.values, color="#1565C0", linewidth=1.5, label="Equity")
    ax2.axhline(result.initial_capital, color="gray", linestyle="--", linewidth=0.8)
    ax2.fill_between(
        eq.index, result.initial_capital, eq.values,
        where=(eq.values >= result.initial_capital), alpha=0.15, color="#4CAF50",
    )
    ax2.fill_between(
        eq.index, result.initial_capital, eq.values,
        where=(eq.values < result.initial_capital), alpha=0.15, color="#F44336",
    )
    ax2.set_ylabel("Equity ($)")
    ax2.set_xlabel("Date")
    ax2.grid(True, alpha=0.25)
    ax2.legend(fontsize=8)

    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150)
    if show:
        plt.show()
    return fig
