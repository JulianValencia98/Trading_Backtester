"""
MT5Loader — loads historical OHLCV data from MetaTrader5.
"""
import os
import pandas as pd
from datetime import datetime
from pathlib import Path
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
        Credentials are read from .env (project root) when not passed explicitly.
        """
        try:
            import MetaTrader5 as mt5
        except ImportError:
            raise ImportError("MetaTrader5 package not installed. Run: pip install MetaTrader5")

        # Load .env from project root if present
        env_path = Path(__file__).resolve().parent.parent / ".env"
        if env_path.exists():
            with open(env_path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, _, val = line.partition("=")
                        os.environ.setdefault(key.strip(), val.strip())

        if login is None:
            raw = os.environ.get("MT5_LOGIN", "0")
            login = int(raw) if raw.isdigit() and int(raw) != 0 else None
        if password is None:
            raw = os.environ.get("MT5_PASSWORD", "")
            password = raw if raw and raw != "your_password_here" else None
        if server is None:
            raw = os.environ.get("MT5_SERVER", "")
            server = raw if raw else None
        if path is None:
            raw = os.environ.get("MT5_PATH", "")
            path = raw if raw else None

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

    def lots_to_size(self, symbol: str, lots: float = 0.01) -> float:
        """
        Convierte volumen en lotes MT5 a unidades brutas para el backtester.

        Fórmula: lots × contract_size
        Ejemplos con 0.01 lotes:
          EURUSD  → 0.01 × 100_000 = 1_000   unidades
          ETHUSD  → 0.01 × 1       = 0.01    ETH
          XAUUSD  → 0.01 × 100     = 1       oz
          BTCUSD  → 0.01 × 1       = 0.01    BTC
          USDJPY  → 0.01 × 100_000 = 1_000   unidades
        """
        import MetaTrader5 as mt5
        if not self._connected:
            self.connect()
        info = mt5.symbol_info(symbol)
        if info is None:
            raise ValueError(f"Symbol '{symbol}' not found in MT5: {mt5.last_error()}")
        return lots * info.trade_contract_size

    def disconnect(self) -> None:
        try:
            import MetaTrader5 as mt5
            mt5.shutdown()
        except Exception:
            pass
        self._connected = False
