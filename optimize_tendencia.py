"""
optimize_tendencia.py — Grid search para TendenciaVelaEnvol sobre EURUSD=X H1.

Parámetros a optimizar:
    slope_lookback  : sensibilidad al filtro de tendencia
    atr_body_factor : fuerza mínima de la vela envolvente
    sl_atr_mult     : distancia del SL en múltiplos de ATR
    rr_ratio        : ratio recompensa:riesgo del TP

Parámetros fijos:
    ma_period=200, atr_period=14, size=100000, max_positions=1
"""
from __future__ import annotations

import os
import sys
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from optimization.grid_search import GridSearch
from reports.html_report import generate_html_report
from reports.console_report import print_report
from strategies.tendencia_velaenvol import TendenciaVelaEnvol

# ── Datos (MT5) ───────────────────────────────────────────────────────────────
SYMBOL    = "EURUSD"
TIMEFRAME = "H1"
COUNT     = 8760          # ~1 año de barras H1

print(f"Cargando {SYMBOL} {TIMEFRAME} ({COUNT} barras) desde MT5...")
from data.mt5_loader import MT5Loader
_loader = MT5Loader()
_loader.connect()
data = _loader.load(SYMBOL, timeframe=TIMEFRAME, count=COUNT)
_loader.disconnect()
print(f"  {len(data)} barras  {data.index[0].date()} → {data.index[-1].date()}\n")

# ── Grid ──────────────────────────────────────────────────────────────────────
param_grid = {
    "slope_lookback":  [3, 5, 10],
    "atr_body_factor": [0.3, 0.5, 0.8],
    "sl_atr_mult":     [1.0, 1.5, 2.0],
    "rr_ratio":        [1.5, 2.0, 2.5],
    # parámetros fijos
    "size":            [100_000],
    "ma_period":       [200],
    "atr_period":      [14],
}
# Total combinaciones: 3×3×3×3 = 81

gs = GridSearch(
    strategy_class=TendenciaVelaEnvol,
    param_grid=param_grid,
    metric="profit_factor",   # objetivo: profit_factor > 1
    initial_capital=10_000,
    commission=0.00005,       # spreads típicos de Forex (~0.5 pip)
    verbose=True,
)

best, all_results = gs.run(data, symbol=SYMBOL, timeframe=TIMEFRAME)
# ── Top 10 ────────────────────────────────────────────────────────────────────
df = gs.results_to_dataframe(all_results)
cols = [
    "slope_lookback", "atr_body_factor", "sl_atr_mult", "rr_ratio",
    "profit_factor", "total_return_pct", "win_rate", "max_drawdown_pct",
    "sharpe_ratio", "total_trades",
]
cols = [c for c in cols if c in df.columns]

print("\n" + "="*70)
print("TOP 10 COMBINACIONES (por profit_factor)")
print("="*70)
print(df[cols].head(10).to_string(index=False))

# ── Mejor resultado detallado ─────────────────────────────────────────────────
print("\n" + "="*70)
print(f"MEJOR COMBINACIÓN → profit_factor={best.score:.4f}")
print("="*70)
print_report(best.result)

# ── Reporte HTML de la mejor combinación ──────────────────────────────────────
reports_dir = os.path.join(os.path.dirname(__file__), "reports_output")
os.makedirs(reports_dir, exist_ok=True)
html_path = os.path.join(reports_dir, "optimization_tendencia_eurusd.html")
generate_html_report(best.result, output_path=html_path)
print(f"\nReporte guardado en: {html_path}")
webbrowser.open(html_path)
