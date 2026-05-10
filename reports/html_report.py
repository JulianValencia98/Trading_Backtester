"""
html_report.py — generates a self-contained HTML report for a backtest result.
"""
from __future__ import annotations

import base64
import io
import os
from datetime import datetime
from typing import Optional

from engine.backtester import BacktestResult


def _fig_to_b64(fig) -> str:
    """Encode a matplotlib figure as a base64 PNG string."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight")
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def generate_html_report(
    result: BacktestResult,
    output_path: Optional[str] = None,
    open_browser: bool = True,
) -> str:
    """
    Generate a self-contained HTML report.

    Args:
        result: BacktestResult from Backtester.run().
        output_path: Path to save the HTML file. Auto-generated if None.
        open_browser: Open the report in the default browser after saving.

    Returns:
        Path to the saved HTML file.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        raise ImportError("matplotlib not installed. Run: pip install matplotlib")

    from reports.charts import plot_equity_curve, plot_drawdown, plot_trade_distribution, plot_price_vs_equity

    fig_eq  = plot_equity_curve(result, show=False)
    fig_dd  = plot_drawdown(result, show=False)
    fig_tr  = plot_trade_distribution(result, show=False) if result.trades else None
    fig_pve = plot_price_vs_equity(result, show=False) if not result.data.empty else None

    img_eq  = _fig_to_b64(fig_eq)
    img_dd  = _fig_to_b64(fig_dd)
    img_tr  = _fig_to_b64(fig_tr)  if fig_tr  else None
    img_pve = _fig_to_b64(fig_pve) if fig_pve else None
    plt.close("all")

    m = result.metrics

    def fmt_money(v):
        return f"${v:,.2f}"

    def fmt_pct(v):
        return f"{v:.2f}%"

    def fmt_num(v, decimals=3):
        return f"{v:.{decimals}f}"

    metrics_html = f"""
    <table>
      <tr><th colspan="2">Capital</th></tr>
      <tr><td>Initial Capital</td><td>{fmt_money(result.initial_capital)}</td></tr>
      <tr><td>Final Equity</td><td>{fmt_money(result.final_equity)}</td></tr>
      <tr><td>Net P&amp;L</td><td>{fmt_money(m.get('net_pnl', 0))}</td></tr>
      <tr><td>Total Return</td><td>{fmt_pct(m.get('total_return_pct', 0))}</td></tr>
      <tr><th colspan="2">Trades</th></tr>
      <tr><td>Total Trades</td><td>{m.get('total_trades', 0)}</td></tr>
      <tr><td>Win Rate</td><td>{fmt_pct(m.get('win_rate', 0) * 100)}</td></tr>
      <tr><td>Profit Factor</td><td>{fmt_num(m.get('profit_factor', 0), 2)}</td></tr>
      <tr><td>Expectancy</td><td>{fmt_money(m.get('expectancy', 0))}</td></tr>
      <tr><td>Avg Win</td><td>{fmt_money(m.get('avg_win', 0))}</td></tr>
      <tr><td>Avg Loss</td><td>{fmt_money(m.get('avg_loss', 0))}</td></tr>
      <tr><td>Largest Win</td><td>{fmt_money(m.get('largest_win', 0))}</td></tr>
      <tr><td>Largest Loss</td><td>{fmt_money(m.get('largest_loss', 0))}</td></tr>
      <tr><th colspan="2">Risk</th></tr>
      <tr><td>Sharpe Ratio</td><td>{fmt_num(m.get('sharpe_ratio', 0))}</td></tr>
      <tr><td>Sortino Ratio</td><td>{fmt_num(m.get('sortino_ratio', 0))}</td></tr>
      <tr><td>Calmar Ratio</td><td>{fmt_num(m.get('calmar_ratio', 0))}</td></tr>
      <tr><td>Max Drawdown</td><td>{fmt_pct(m.get('max_drawdown_pct', 0))}</td></tr>
      <tr><td>Avg Duration (min)</td><td>{fmt_num(m.get('avg_duration_min', 0), 1)}</td></tr>
    </table>
    """

    trades_rows = ""
    for t in result.trades[:200]:  # limit to 200 rows in HTML
        color = "#c8e6c9" if t.is_winner else "#ffcdd2"
        trades_rows += (
            f"<tr style='background:{color}'>"
            f"<td>{t.entry_time.strftime('%Y-%m-%d %H:%M')}</td>"
            f"<td>{t.exit_time.strftime('%Y-%m-%d %H:%M')}</td>"
            f"<td>{t.direction.upper()}</td>"
            f"<td>{t.entry_price:.5f}</td>"
            f"<td>{t.exit_price:.5f}</td>"
            f"<td>{t.size}</td>"
            f"<td>${t.pnl:.2f}</td>"
            f"<td>{t.exit_reason}</td>"
            f"</tr>\n"
        )

    img_tr_html = (
        f'<h2>Trade Analysis</h2><img src="data:image/png;base64,{img_tr}" />'
        if img_tr else ""
    )

    img_pve_html = (
        f'<h2>Price vs Equity</h2><img src="data:image/png;base64,{img_pve}" />'
        if img_pve else ""
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Backtest Report — {result.strategy_name}</title>
  <style>
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f5f5f5; margin: 0; padding: 20px; color: #333; }}
    h1 {{ color: #1565C0; border-bottom: 2px solid #1565C0; padding-bottom: 8px; }}
    h2 {{ color: #1976D2; margin-top: 32px; }}
    .meta {{ background: #e3f2fd; border-radius: 8px; padding: 12px 20px; margin-bottom: 24px; }}
    .meta span {{ margin-right: 24px; font-size: 0.95em; }}
    table {{ border-collapse: collapse; width: 100%; max-width: 600px; background: white;
             border-radius: 8px; overflow: hidden; box-shadow: 0 1px 4px rgba(0,0,0,.15); }}
    th {{ background: #1565C0; color: white; padding: 10px 14px; text-align: left; }}
    td {{ padding: 8px 14px; border-bottom: 1px solid #eee; }}
    tr:hover td {{ background: #f0f4ff; }}
    .trades-table {{ max-width: 100%; }}
    img {{ max-width: 100%; border-radius: 8px; box-shadow: 0 1px 6px rgba(0,0,0,.2); margin: 12px 0; }}
    footer {{ margin-top: 40px; color: #999; font-size: 0.85em; }}
  </style>
</head>
<body>
  <h1>Backtest Report — {result.strategy_name}</h1>
  <div class="meta">
    <span><b>Symbol:</b> {result.symbol}</span>
    <span><b>Timeframe:</b> {result.timeframe}</span>
    <span><b>Period:</b> {result.start.strftime('%Y-%m-%d')} → {result.end.strftime('%Y-%m-%d')}</span>
    <span><b>Params:</b> {result.params}</span>
  </div>

  <h2>Performance Metrics</h2>
  {metrics_html}

  <h2>Equity Curve</h2>
  <img src="data:image/png;base64,{img_eq}" />

  <h2>Drawdown</h2>
  <img src="data:image/png;base64,{img_dd}" />

  {img_pve_html}

  {img_tr_html}

  <h2>Trade Log (first 200)</h2>
  <table class="trades-table">
    <tr>
      <th>Entry</th><th>Exit</th><th>Dir</th><th>Entry Price</th>
      <th>Exit Price</th><th>Size</th><th>P&amp;L</th><th>Exit Reason</th>
    </tr>
    {trades_rows}
  </table>

  <footer>Generated {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} — Trading Backtester</footer>
</body>
</html>"""

    if output_path is None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"{result.strategy_name}_{result.symbol}_{result.timeframe}_{ts}.html"

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"[Report] Saved: {output_path}")

    if open_browser:
        import webbrowser
        webbrowser.open(f"file:///{os.path.abspath(output_path)}")

    return output_path
