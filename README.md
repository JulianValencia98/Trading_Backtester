# Trading Backtester

Motor de backtesting independiente para estrategias de trading. Completamente desacoplado del framework de bots en vivo ([Framework_Trading_Alg](../Framework_Trading_Alg/README.md)).

Soporta múltiples fuentes de datos, optimización de parámetros con grid search, validación walk-forward y generación de reportes en consola, gráficos y HTML.

---

## Características

- **Múltiples fuentes de datos**: MetaTrader5, CSV, Yahoo Finance.
- **Motor bar-a-bar** con gestión completa de posiciones (SL/TP, múltiples posiciones).
- **Métricas de performance**: Sharpe, Sortino, Calmar, drawdown, win rate, profit factor, expectancy, R:R.
- **Grid Search**: optimización exhaustiva de parámetros.
- **Walk-Forward**: validación IS/OOS para evitar overfitting (rolling o anchored).
- **Reportes**: consola, gráficos matplotlib y HTML auto-contenido.
- **Interfaz de estrategia propia**: completamente independiente del framework de bots.

---

## Requisitos

- Python 3.10+
- Ver [requirements.txt](requirements.txt)

```powershell
pip install -r requirements.txt
```

---

## Estructura del proyecto

```
Trading_Backtester/
├── main.py                            # Entry point con ejemplos de uso
├── requirements.txt
├── data/
│   ├── mt5_loader.py                  # Carga datos de MetaTrader5
│   ├── csv_loader.py                  # Carga datos de archivos CSV
│   └── yahoo_loader.py                # Carga datos de Yahoo Finance (yfinance)
├── engine/
│   ├── trade.py                       # Dataclass Trade (resultado de un trade)
│   ├── portfolio.py                   # Gestión de posiciones y equity durante el backtest
│   └── backtester.py                  # Motor principal bar-a-bar → BacktestResult
├── strategy/
│   └── strategy_base.py               # Clase base abstracta para estrategias
├── metrics/
│   └── performance.py                 # Cálculo de métricas de performance
├── optimization/
│   ├── grid_search.py                 # Optimización por grid search exhaustivo
│   └── walk_forward.py                # Walk-forward IS/OOS analysis
├── reports/
│   ├── console_report.py              # Reporte de texto en consola
│   ├── charts.py                      # Gráficos matplotlib (equity, drawdown, trades)
│   └── html_report.py                 # Reporte HTML auto-contenido con imágenes embebidas
└── strategies/
    └── moving_average_cross.py        # Estrategia de ejemplo: cruce de medias móviles
```

---

## Inicio rápido

```powershell
python main.py
```

Por defecto descarga `BTC-USD` de Yahoo Finance (3 años, timeframe diario) y ejecuta un backtest con `MovingAverageCross`. Genera reporte en consola, gráficos y HTML en la carpeta `reports_output/`.

---

## Fuentes de datos

### Yahoo Finance (sin dependencias adicionales de broker)

```python
from data.yahoo_loader import YahooLoader

loader = YahooLoader()
data = loader.load("BTC-USD", timeframe="D1", period="2y")
# También: "AAPL", "EURUSD=X", "GC=F" (Gold), etc.
```

**Timeframes disponibles:** `M1`, `M2`, `M5`, `M15`, `M30`, `H1`, `H4`, `D1`, `W1`, `MN1`

### MetaTrader5

```python
from data.mt5_loader import MT5Loader

loader = MT5Loader()
loader.connect()   # Usa terminal MT5 ya abierto, o pasa login/password/server
data = loader.load("EURUSD", timeframe="H1", count=2000)
loader.disconnect()
```

### CSV

```python
from data.csv_loader import CSVLoader

loader = CSVLoader()
data = loader.load("path/to/data.csv")
# Columnas requeridas: time/date, open, high, low, close (volume opcional)
# Detección automática de columnas — pasa time_column= si no se detecta
```

Todos los loaders retornan un `pd.DataFrame` con columnas `open, high, low, close, volume` e índice `DatetimeIndex` llamado `time`.

---

## Crear una estrategia

Hereda de `StrategyBase` e implementa `on_bar()`. Opcionalmente sobrescribe `on_start()` y `on_end()`.

```python
# strategies/mi_estrategia.py
from strategy.strategy_base import StrategyBase
from typing import Optional, Dict, Any
import pandas as pd

class MiEstrategia(StrategyBase):
    def __init__(self, fast: int = 10, slow: int = 50, size: float = 1.0):
        super().__init__(fast=fast, slow=slow, size=size)  # params se guardan automáticamente
        self.fast = fast
        self.slow = slow
        self.size = size

    def on_start(self, data: pd.DataFrame) -> None:
        """Se llama una vez antes del loop. Úsalo para pre-calcular indicadores."""
        data["ma_fast"] = data["close"].rolling(self.fast).mean()
        data["ma_slow"] = data["close"].rolling(self.slow).mean()

    def on_bar(self, data: pd.DataFrame, index: int, portfolio) -> Optional[Dict[str, Any]]:
        """Se llama en cada barra. Retorna un signal dict o None."""
        if index < self.slow:
            return None

        fast_now  = data["ma_fast"].iloc[index]
        fast_prev = data["ma_fast"].iloc[index - 1]
        slow_now  = data["ma_slow"].iloc[index]
        slow_prev = data["ma_slow"].iloc[index - 1]

        price = float(data["close"].iloc[index])

        if fast_prev <= slow_prev and fast_now > slow_now:
            return {"action": "buy",  "size": self.size, "close_before_open": True}
        if fast_prev >= slow_prev and fast_now < slow_now:
            return {"action": "sell", "size": self.size, "close_before_open": True}
        return None
```

### Formato del signal dict

| Campo | Tipo | Descripción | Default |
|---|---|---|---|
| `action` | `str` | `"buy"`, `"sell"`, `"close_all"`, `"hold"` | — |
| `size` | `float` | Tamaño de posición (lots/units) | `1.0` |
| `sl` | `float \| None` | Precio de stop-loss | `None` |
| `tp` | `float \| None` | Precio de take-profit | `None` |
| `close_before_open` | `bool` | Cerrar posición existente antes de abrir | `True` |
| `max_positions` | `int` | Máximo de posiciones simultáneas | `1` |
| `tags` | `dict` | Metadata adjunta al trade (para análisis) | `{}` |

Retornar `None` equivale a `{"action": "hold"}`.

---

## Ejecutar un backtest

```python
from engine.backtester import Backtester
from strategies.mi_estrategia import MiEstrategia
from data.yahoo_loader import YahooLoader

data = YahooLoader().load("BTC-USD", timeframe="D1", period="3y")

strategy = MiEstrategia(fast=10, slow=50, size=1.0)
bt = Backtester(initial_capital=10_000, commission=0.0001)
result = bt.run(strategy, data, symbol="BTC-USD", timeframe="D1")

print(result.metrics)
print(f"Total return: {result.total_return * 100:.2f}%")
```

---

## Reportes

### Consola

```python
from reports.console_report import print_report
print_report(result)
```

Muestra: capital inicial/final, return, trades, win rate, profit factor, expectancy, Sharpe, Sortino, Calmar, drawdown, duración media.

### Gráficos (matplotlib)

```python
from reports.charts import show_all
show_all(result, save_dir="reports_output/")
# Genera: equity curve, drawdown, distribución de P&L
```

### HTML auto-contenido

```python
from reports.html_report import generate_html_report
generate_html_report(result, output_path="reports_output/report.html")
# Abre automáticamente en el navegador
```

---

## Optimización — Grid Search

Prueba todas las combinaciones de parámetros y las rankea por la métrica elegida.

```python
from optimization.grid_search import GridSearch
from strategies.mi_estrategia import MiEstrategia

gs = GridSearch(
    strategy_class=MiEstrategia,
    param_grid={
        "fast": [5, 10, 20],
        "slow": [50, 100, 200],
    },
    metric="sharpe_ratio",       # o "total_return_pct", "profit_factor", etc.
    initial_capital=10_000,
    commission=0.0001,
)

best, all_results = gs.run(data, symbol="BTC-USD", timeframe="D1")

print(f"Mejores parámetros: {best.params}")
print(f"Sharpe: {best.score:.4f}")

df = gs.results_to_dataframe(all_results)
print(df.head(10))
```

---

## Validación — Walk-Forward

Divide los datos en ventanas IS (in-sample) / OOS (out-of-sample). Optimiza en IS y valida en OOS para evitar overfitting.

```python
from optimization.walk_forward import WalkForward

wf = WalkForward(
    strategy_class=MiEstrategia,
    param_grid={"fast": [5, 10, 20], "slow": [50, 100]},
    is_periods=400,      # Barras de entrenamiento por ventana
    oos_periods=100,     # Barras de validación por ventana
    step=100,            # Desplazamiento entre ventanas
    anchored=False,      # False = rolling window, True = expanding window
    metric="sharpe_ratio",
    initial_capital=10_000,
)

wf_result = wf.run(data, symbol="BTC-USD", timeframe="D1")

# Resumen por ventana
print(wf_result.summary_dataframe())

# Métricas OOS combinadas de todas las ventanas
print(wf_result.combined_oos_metrics)
```

**Rolling vs Anchored:**
- `anchored=False` (rolling): la ventana IS siempre tiene el mismo tamaño y avanza — simula mejor las condiciones de mercado cambiantes.
- `anchored=True` (expanding): la ventana IS siempre empieza desde el inicio — acumula más historia con el tiempo.

---

## Métricas disponibles

| Métrica | Descripción |
|---|---|
| `total_trades` | Número total de trades |
| `winning_trades` / `losing_trades` | Conteo de ganadores/perdedores |
| `win_rate` | Tasa de éxito (0–1) |
| `net_pnl` | P&L neto en divisa de cuenta |
| `total_return_pct` | Retorno total en % |
| `avg_win` / `avg_loss` | P&L medio de ganadores/perdedores |
| `largest_win` / `largest_loss` | Mayor ganancia/pérdida individual |
| `profit_factor` | Gross profit / Gross loss |
| `expectancy` | P&L esperado por trade |
| `avg_rrr` | Reward:Risk ratio promedio |
| `sharpe_ratio` | Sharpe anualizado |
| `sortino_ratio` | Sortino anualizado |
| `calmar_ratio` | Return anual / Max drawdown |
| `max_drawdown_pct` | Máximo drawdown en % |
| `avg_duration_min` | Duración media de trades en minutos |

---

## Relación con Framework_Trading_Alg

| | Framework_Trading_Alg | Trading_Backtester |
|---|---|---|
| **Propósito** | Trading en vivo con MT5 | Backtesting y optimización |
| **Estrategias** | Heredan `StrategyBase` de `strategies/` | Heredan `StrategyBase` de `strategy/` |
| **Dependencia MT5** | Obligatoria | Opcional (solo si usas MT5Loader) |
| **Ejecución** | Tiempo real, threading | Simulación histórica |
| **Salida** | Órdenes reales + logs + Telegram | Métricas, gráficos, HTML |

Las estrategias de ambos proyectos son intencionalmente **independientes** entre sí. Para portar una estrategia del backtester al framework (o viceversa), reimplementa la lógica de señales en la interfaz correspondiente.
