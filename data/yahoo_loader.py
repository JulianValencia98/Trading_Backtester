"""
YahooLoader — loads historical OHLCV data from Yahoo Finance via yfinance.
"""
import pandas as pd
from datetime import datetime
from typing import Optional


class YahooLoader:
    """Loads OHLCV data from Yahoo Finance."""

    INTERVAL_MAP = {
        "M1": "1m", "M2": "2m", "M5": "5m", "M15": "15m", "M30": "30m",
        "H1": "1h", "H4": "4h", "D1": "1d", "W1": "1wk", "MN1": "1mo",
    }

    def load(
        self,
        symbol: str,
        timeframe: str = "D1",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        period: str = "1y",
    ) -> pd.DataFrame:
        """
        Load OHLCV data from Yahoo Finance.

        Args:
            symbol: Yahoo Finance ticker (e.g. 'AAPL', 'BTC-USD', 'EURUSD=X').
            timeframe: Timeframe string (M1, M5, H1, D1, W1, MN1).
            start_date: Start date (overrides period if set).
            end_date: End date.
            period: Period string used when start_date is None (e.g. '1y', '6mo').

        Returns:
            DataFrame with columns: open, high, low, close, volume.
            Index is a DatetimeIndex named 'time'.
        """
        try:
            import yfinance as yf
        except ImportError:
            raise ImportError("yfinance not installed. Run: pip install yfinance")

        interval = self.INTERVAL_MAP.get(timeframe.upper())
        if interval is None:
            raise ValueError(f"Unknown timeframe '{timeframe}'. Valid: {list(self.INTERVAL_MAP.keys())}")

        ticker = yf.Ticker(symbol)

        if start_date:
            df = ticker.history(start=start_date, end=end_date, interval=interval)
        else:
            df = ticker.history(period=period, interval=interval)

        if df.empty:
            raise ValueError(f"No data returned from Yahoo Finance for {symbol} {timeframe}.")

        df.columns = [c.lower() for c in df.columns]
        df.index.name = "time"
        df.index = pd.to_datetime(df.index)
        # Remove timezone info for consistency
        if df.index.tz is not None:
            df.index = df.index.tz_localize(None)

        cols = ["open", "high", "low", "close"]
        if "volume" in df.columns:
            cols.append("volume")

        return df[cols].astype(float)
