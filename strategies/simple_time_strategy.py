"""
SimpleTimeStrategy — adaptación para el backtester de la estrategia live del Framework_Trading_Alg.

Lógica original:
    - Abre una posición BUY.
    - La mantiene 20 minutos.
    - La cierra y abre otra BUY inmediatamente.
    - Bucle continuo: buy → esperar 20 min → cerrar → buy.

Cambios respecto a la versión live:
    - Sin dependencias de MetaTrader5.
    - Interfaz on_bar() en lugar de generate_signal() / calculate_sl_tp().
    - SL/TP como distancia fija en precio (no en USD, ya que el backtester
      trabaja directamente con precios del DataFrame).
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

import pandas as pd

from strategy.strategy_base import StrategyBase


class SimpleTimeStrategy(StrategyBase):
    """
    Estrategia de tiempo fijo: buy → hold 20 min → close → buy.

    Parameters:
        fixed_lot (float): Tamaño de posición fijo. Default 0.05.
        sl_distance (float): Distancia del SL desde el precio de entrada (en precio). Default 100.
        tp_distance (float): Distancia del TP desde el precio de entrada (en precio). Default 100.
        hold_minutes (int): Minutos que mantiene cada posición abierta. Default 20.
    """

    def __init__(
        self,
        fixed_lot: float = 0.05,
        sl_distance: float = 100.0,
        tp_distance: float = 100.0,
        hold_minutes: int = 20,
    ) -> None:
        super().__init__(
            fixed_lot=fixed_lot,
            sl_distance=sl_distance,
            tp_distance=tp_distance,
            hold_minutes=hold_minutes,
        )
        self.fixed_lot = fixed_lot
        self.sl_distance = sl_distance
        self.tp_distance = tp_distance
        self.hold_minutes = hold_minutes

        self._position_open_time: Optional[datetime] = None

    # ------------------------------------------------------------------ #
    #  Helpers                                                             #
    # ------------------------------------------------------------------ #

    def _get_bar_time(self, data: pd.DataFrame, index: int) -> datetime:
        """Devuelve el timestamp de la barra actual."""
        ts = data.index[index]
        if isinstance(ts, pd.Timestamp):
            return ts.to_pydatetime()
        return ts

    def _minutes_since_open(self, current_time: datetime) -> float:
        """Minutos transcurridos desde que se abrió la posición."""
        if self._position_open_time is None:
            return 0.0
        delta = current_time - self._position_open_time
        return delta.total_seconds() / 60.0

    # ------------------------------------------------------------------ #
    #  StrategyBase interface                                              #
    # ------------------------------------------------------------------ #

    def on_start(self, data: pd.DataFrame) -> None:
        """Reinicia el estado interno al comienzo de cada backtest."""
        self._position_open_time = None

    def on_bar(
        self,
        data: pd.DataFrame,
        index: int,
        portfolio,
    ) -> Optional[dict]:
        current_time = self._get_bar_time(data, index)
        entry_price = data["close"].iloc[index]

        sl = entry_price - self.sl_distance
        tp = entry_price + self.tp_distance

        has_position = len(portfolio.open_positions) > 0

        # Sin posición abierta → abrir BUY
        if not has_position:
            self._position_open_time = current_time
            return {
                "action": "buy",
                "size": self.fixed_lot,
                "sl": sl,
                "tp": tp,
                "close_before_open": True,
                "max_positions": 1,
            }

        # Con posición abierta → comprobar si pasaron hold_minutes
        if self._minutes_since_open(current_time) >= self.hold_minutes:
            self._position_open_time = current_time
            return {
                "action": "buy",
                "size": self.fixed_lot,
                "sl": sl,
                "tp": tp,
                "close_before_open": True,   # cierra la anterior y abre nueva
                "max_positions": 1,
            }

        return {"action": "hold"}
