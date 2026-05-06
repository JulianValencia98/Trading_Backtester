"""
MT5Loader — loads historical OHLCV data from MetaTrader5.
"""
import pandas as pd
from datetime import datetime
from typing import Optional

TIMEFRAME_MAP = {
    "M1": 1, "M2": 2, "M3": 3, "M4": 4, "M5": 5,
    "M6": 6, "M10": 10, "M12": 12, "M15": 15, "M20": 20,
    "M30": 30, "H1": 16385, "H2": 16386, "H3": 16387,
    "H4": 16388, "H6": 16390, "H8": 16392, "H12": 16396,
    "D1": 16408, "W1": 32769, "MN1": 49153,
}


class MT5Loader:
    """Loads OHLCV data from MetaTrader5."""

    def __init__(self) -> None:
        self._connected = False

    def connect(self, login: Optional[int] = None, password: Optional[str] = None,
                server: Optional[str] = None, path: Optional[str] = None) -> bool:
        """
        Initialize connection to MT5 terminal.
        If no credentials are provided it tries to use an already running terminal.
        """
        try:
            import MetaTrader5 as mt5
        except ImportError:
            raise ImportError("MetaTrader5 package not installed. Run: pip install MetaTrader5")

        kwargs = {}
        if path:
            kwargs["path"] = path
        if login:
            kwargs["login"] = login
        if password:
            kwargs["password"] = password
        if server:
            kwargs["server"] = server

        self._connected = mt5.initialize(**kwargs)
        if not self._connected:
            raise ConnectionError(f"MT5 initialization failed: {mt5.last_error()}")
        return self._connected

    def load(
        self,
        symbol: str,
        timeframe: str = "H1",
        count: int = 1000,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> pd.DataFrame:
        """
        Load OHLCV bars from MT5.

        Returns a DataFrame with columns: open, high, low, close, volume, time (index).
        """
        import MetaTrader5 as mt5

        if not self._connected:
            self.connect()

        tf = TIMEFRAME_MAP.get(timeframe.upper())
        if tf is None:
            raise ValueError(f"Unknown timeframe '{timeframe}'. Valid: {list(TIMEFRAME_MAP.keys())}")

        if start_date and end_date:
            bars = mt5.copy_rates_range(symbol, tf, start_date, end_date)
        elif start_date:
            bars = mt5.copy_rates_from(symbol, tf, start_date, count)
        else:
            bars = mt5.copy_rates_from_pos(symbol, tf, 0, count)

        if bars is None or len(bars) == 0:
            raise ValueError(f"No data returned for {symbol} {timeframe}: {mt5.last_error()}")

        df = pd.DataFrame(bars)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        df.set_index("time", inplace=True)
        df.rename(columns={
            "open": "open", "high": "high", "low": "low",
            "close": "close", "tick_volume": "volume"
        }, inplace=True)
        df = df[["open", "high", "low", "close", "volume"]]
        return df

    def disconnect(self) -> None:
        try:
            import MetaTrader5 as mt5
            mt5.shutdown()
        except Exception:
            pass
        self._connected = False
