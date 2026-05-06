"""
console_report.py — prints a formatted backtest summary to stdout.
"""
from __future__ import annotations

from engine.backtester import BacktestResult


def print_report(result: BacktestResult) -> None:
    """Print a full backtest report to the console."""
    m = result.metrics
    sep = "=" * 60

    print(f"\n{sep}")
    print(f"  BACKTEST REPORT — {result.strategy_name}")
    print(sep)
    print(f"  Symbol    : {result.symbol}")
    print(f"  Timeframe : {result.timeframe}")
    print(f"  Period    : {result.start.strftime('%Y-%m-%d')} → {result.end.strftime('%Y-%m-%d')}")
    print(f"  Params    : {result.params}")
    print(sep)

    print(f"\n  {'CAPITAL':30s} {'':>10s}")
    print(f"  {'Initial capital':30s} {'${:>12,.2f}'.format(result.initial_capital):>12}")
    print(f"  {'Final equity':30s} {'${:>12,.2f}'.format(result.final_equity):>12}")
    print(f"  {'Net P&L':30s} {'${:>12,.2f}'.format(m.get('net_pnl', 0)):>12}")
    print(f"  {'Total return':30s} {'{:>11.2f}%'.format(m.get('total_return_pct', 0)):>12}")

    print(f"\n  {'TRADES':30s}")
    print(f"  {'Total trades':30s} {m.get('total_trades', 0):>12}")
    print(f"  {'Winning trades':30s} {m.get('winning_trades', 0):>12}")
    print(f"  {'Losing trades':30s} {m.get('losing_trades', 0):>12}")
    print(f"  {'Win rate':30s} {'{:>11.1f}%'.format(m.get('win_rate', 0) * 100):>12}")

    print(f"\n  {'P&L ANALYSIS':30s}")
    print(f"  {'Avg win':30s} {'${:>12,.2f}'.format(m.get('avg_win', 0)):>12}")
    print(f"  {'Avg loss':30s} {'${:>12,.2f}'.format(m.get('avg_loss', 0)):>12}")
    print(f"  {'Largest win':30s} {'${:>12,.2f}'.format(m.get('largest_win', 0)):>12}")
    print(f"  {'Largest loss':30s} {'${:>12,.2f}'.format(m.get('largest_loss', 0)):>12}")
    print(f"  {'Profit factor':30s} {'{:>12.2f}'.format(m.get('profit_factor', 0)):>12}")
    print(f"  {'Expectancy (per trade)':30s} {'${:>12,.2f}'.format(m.get('expectancy', 0)):>12}")
    print(f"  {'Avg reward:risk ratio':30s} {'{:>12.2f}'.format(m.get('avg_rrr', 0)):>12}")

    print(f"\n  {'RISK METRICS':30s}")
    print(f"  {'Sharpe ratio':30s} {'{:>12.3f}'.format(m.get('sharpe_ratio', 0)):>12}")
    print(f"  {'Sortino ratio':30s} {'{:>12.3f}'.format(m.get('sortino_ratio', 0)):>12}")
    print(f"  {'Calmar ratio':30s} {'{:>12.3f}'.format(m.get('calmar_ratio', 0)):>12}")
    print(f"  {'Max drawdown':30s} {'{:>11.2f}%'.format(m.get('max_drawdown_pct', 0)):>12}")
    print(f"  {'Avg trade duration':30s} {'{:>10.1f} min'.format(m.get('avg_duration_min', 0)):>12}")

    print(f"\n{sep}\n")
