"""
multi_symbol_backtest.py — Backtest de TendenciaVelaEnvol con parámetros
óptimos sobre múltiples símbolos via MT5.

Parámetros fijos (resultado del grid search sobre EURUSD H1):
    slope_lookback=10, atr_body_factor=0.8, sl_atr_mult=1.0,
    rr_ratio=2.5, ma_period=200, atr_period=14
"""
from __future__ import annotations

import os
import sys
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
from data.mt5_loader import MT5Loader
from engine.backtester import Backtester
from reports.console_report import print_report
from reports.html_report import generate_html_report
from strategies.tendencia_velaenvol import TendenciaVelaEnvol

# ── Configuración ─────────────────────────────────────────────────────────────
TIMEFRAME      = "H1"
COUNT          = 8760       # ~1 año de barras H1
INITIAL_CAP    = 10_000
COMMISSION     = 0.00005    # ~0.5 pip spread

# Tamaño por categoría (ajustado a la escala de precios de cada activo)
SYMBOLS = [
    # Forex majors
    ("EURUSD",  100_000),
    ("GBPUSD",  100_000),
    ("USDJPY",    1_000),   # JPY ~150 — size reducido para escala equivalente
    ("USDCHF",  100_000),
    ("AUDUSD",  100_000),
    # Forex crosses
    ("EURJPY",    1_000),   # JPY cross
    ("GBPJPY",    1_000),   # JPY cross
    ("EURGBP",  100_000),
    # Oro
    ("XAUUSD",  1),
    # Índices
    ("US30",    1),
    # Crypto
    ("BTCUSD",  0.05),
    ("ETHUSD",  0.5),
]

# ── Conexión MT5 ──────────────────────────────────────────────────────────────
loader = MT5Loader()
loader.connect()

# ── Loop de backtests ─────────────────────────────────────────────────────────
results_summary = []

for symbol, size in SYMBOLS:
    try:
        print(f"\n{'─'*55}")
        print(f"  Cargando {symbol} {TIMEFRAME}  (size={size})...")
        data = loader.load(symbol, timeframe=TIMEFRAME, count=COUNT)
        print(f"  {len(data)} barras  {data.index[0].date()} → {data.index[-1].date()}")

        strategy = TendenciaVelaEnvol(size=size)
        bt = Backtester(initial_capital=INITIAL_CAP, commission=COMMISSION)
        result = bt.run(strategy, data, symbol=symbol, timeframe=TIMEFRAME)

        m = result.metrics
        results_summary.append({
            "symbol":          symbol,
            "size":            size,
            "trades":          int(m.get("total_trades", 0)),
            "win_rate_%":      round(m.get("win_rate", 0) * 100, 1),
            "profit_factor":   round(m.get("profit_factor", 0), 3),
            "return_%":        round(m.get("total_return_pct", 0), 2),
            "max_dd_%":        round(m.get("max_drawdown_pct", 0), 2),
            "sharpe":          round(m.get("sharpe_ratio", 0), 3),
        })
        print(f"  → PF={m.get('profit_factor',0):.3f}  "
              f"Ret={m.get('total_return_pct',0):.1f}%  "
              f"DD={m.get('max_drawdown_pct',0):.1f}%  "
              f"Trades={int(m.get('total_trades',0))}")

    except Exception as e:
        print(f"  [!] Error en {symbol}: {e}")
        results_summary.append({"symbol": symbol, "size": size, "error": str(e)})

loader.disconnect()

# ── Tabla resumen ─────────────────────────────────────────────────────────────
df = pd.DataFrame(results_summary)

print("\n\n" + "=" * 70)
print("  RESUMEN MULTI-SÍMBOLO — TendenciaVelaEnvol (parámetros óptimos)")
print("=" * 70)

if "profit_factor" in df.columns:
    df_clean = df.dropna(subset=["profit_factor"]).sort_values("profit_factor", ascending=False)
    print(df_clean[[
        "symbol", "trades", "win_rate_%", "profit_factor",
        "return_%", "max_dd_%", "sharpe"
    ]].to_string(index=False))

# ── Mejor símbolo → reporte HTML ──────────────────────────────────────────────
reports_dir = os.path.join(os.path.dirname(__file__), "reports_output")
os.makedirs(reports_dir, exist_ok=True)

csv_path = os.path.join(reports_dir, "multi_symbol_summary.csv")
df.to_csv(csv_path, index=False)
print(f"\n  Tabla guardada en: {csv_path}")
