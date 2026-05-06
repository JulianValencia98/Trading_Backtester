"""
CSVLoader — loads historical OHLCV data from CSV files.

Expected columns (case-insensitive): time/date, open, high, low, close, volume (optional).
"""
import pandas as pd
from typing import Optional


class CSVLoader:
    """Loads OHLCV data from a CSV file."""

    COLUMN_ALIASES = {
        "date": "time", "datetime": "time", "timestamp": "time",
        "o": "open", "h": "high", "l": "low", "c": "close",
        "vol": "volume", "tick_volume": "volume",
    }

    def load(self, filepath: str, time_column: Optional[str] = None,
             date_format: Optional[str] = None) -> pd.DataFrame:
        """
        Load CSV file and return a normalized OHLCV DataFrame.

        Args:
            filepath: Path to the CSV file.
            time_column: Name of the datetime column (auto-detected if None).
            date_format: strptime format string for parsing dates (optional).

        Returns:
            DataFrame with columns: open, high, low, close, volume (if present).
            Index is a DatetimeIndex named 'time'.
        """
        df = pd.read_csv(filepath)
        df.columns = [c.strip().lower() for c in df.columns]

        # Normalize column names via aliases
        df.rename(columns=self.COLUMN_ALIASES, inplace=True)

        # Detect time column
        if time_column:
            time_col = time_column.lower()
        elif "time" in df.columns:
            time_col = "time"
        else:
            raise ValueError(
                f"Cannot detect time column. Available columns: {list(df.columns)}. "
                "Pass time_column='your_column_name'."
            )

        if date_format:
            df[time_col] = pd.to_datetime(df[time_col], format=date_format)
        else:
            df[time_col] = pd.to_datetime(df[time_col], infer_datetime_format=True)

        df.set_index(time_col, inplace=True)
        df.index.name = "time"
        df.sort_index(inplace=True)

        required = {"open", "high", "low", "close"}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"CSV is missing required columns: {missing}")

        cols = ["open", "high", "low", "close"]
        if "volume" in df.columns:
            cols.append("volume")

        return df[cols].astype(float)
