"""
main.py — Interactive launcher for the Trading Backtester.

Flow:
  1. Auto-discovers all strategies in the strategies/ folder.
  2. Asks which strategy to run.
  3. Asks for strategy parameters (shows defaults, Enter to keep them).
  4. Asks for data source, symbol, timeframe and period.
  5. Runs the backtest, prints the report and opens the HTML in the browser.
"""
from __future__ import annotations

import importlib
import inspect
import os
import sys
import webbrowser
from pathlib import Path

# Ensure project root is in path when running as a script
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from strategy.strategy_base import StrategyBase
from engine.backtester import Backtester
from reports.console_report import print_report
from reports.html_report import generate_html_report


# ──────────────────────────────────────────────────────────────────────────────
# .env helpers
# ──────────────────────────────────────────────────────────────────────────────

ENV_PATH = Path(__file__).resolve().parent / ".env"


def _load_env() -> dict[str, str]:
    """Parse .env and return a dict of key→value (strips comments, blank lines)."""
    result: dict[str, str] = {}
    if not ENV_PATH.exists():
        return result
    with open(ENV_PATH, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, val = line.partition("=")
                result[key.strip()] = val.strip()
    return result


def _save_env(values: dict[str, str]) -> None:
    """Rewrite .env preserving comment lines and updating key values."""
    lines: list[str] = []
    written: set[str] = set()

    if ENV_PATH.exists():
        with open(ENV_PATH, encoding="utf-8-sig") as f:
            for line in f:
                stripped = line.strip()
                if stripped and not stripped.startswith("#") and "=" in stripped:
                    key = stripped.partition("=")[0].strip()
                    if key in values:
                        lines.append(f"{key}={values[key]}\n")
                        written.add(key)
                    else:
                        lines.append(line if line.endswith("\n") else line + "\n")
                else:
                    lines.append(line if line.endswith("\n") else line + "\n")

    # Append any new keys not already in the file
    for key, val in values.items():
        if key not in written:
            lines.append(f"{key}={val}\n")

    with open(ENV_PATH, "w") as f:
        f.writelines(lines)


# ──────────────────────────────────────────────────────────────────────────────
# Strategy discovery
# ──────────────────────────────────────────────────────────────────────────────

def discover_strategies() -> dict[str, type]:
    """
    Scans the strategies/ folder and returns a dict {ClassName: class}
    for every StrategyBase subclass found.
    """
    strategies_dir = os.path.join(os.path.dirname(__file__), "strategies")
    found: dict[str, type] = {}

    for filename in sorted(os.listdir(strategies_dir)):
        if not filename.endswith(".py") or filename.startswith("_"):
            continue
        module_name = f"strategies.{filename[:-3]}"
        try:
            module = importlib.import_module(module_name)
        except Exception as e:
            print(f"  [!] Could not import {module_name}: {e}")
            continue

        for name, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, StrategyBase) and obj is not StrategyBase:
                found[name] = obj

    return found


# ──────────────────────────────────────────────────────────────────────────────
# Interactive helpers
# ──────────────────────────────────────────────────────────────────────────────

def _ask(prompt: str, default: str = "") -> str:
    """Print prompt, return stripped input (or default if empty)."""
    suffix = f" [{default}]" if default != "" else ""
    value = input(f"  {prompt}{suffix}: ").strip()
    return value if value else str(default)


def _cast(value: str, original):
    """Cast a string value to the same type as `original`."""
    if isinstance(original, bool):
        return value.lower() in ("true", "1", "yes", "y")
    if isinstance(original, int):
        return int(value)
    if isinstance(original, float):
        return float(value)
    return value


def ask_strategy_params(strategy_class: type) -> dict:
    """
    Inspects the strategy __init__ signature and asks the user for each
    parameter. Pressing Enter keeps the default value.
    """
    sig = inspect.signature(strategy_class.__init__)
    params: dict = {}

    skip = {"self"}
    has_params = any(
        p.name not in skip and p.default is not inspect.Parameter.empty
        for p in sig.parameters.values()
    )

    if not has_params:
        return params

    print("\n  Strategy parameters (press Enter to use default):")
    for name, param in sig.parameters.items():
        if name in skip:
            continue
        if param.default is inspect.Parameter.empty:
            raw = _ask(name)
            params[name] = raw
        else:
            default = param.default
            raw = _ask(name, default)
            params[name] = _cast(raw, default)

    return params


def ask_data_config() -> tuple:
    """
    Asks the user for data source, symbol, timeframe and period/count.
    Returns (source, symbol, timeframe, period, mt5_creds) where mt5_creds
    is a dict with MT5 connection kwargs (empty for other sources).
    """
    print("\n  Data source:")
    print("    1. Yahoo Finance (default)")
    print("    2. CSV file")
    print("    3. MetaTrader 5")
    source_choice = _ask("Choose", "1")

    if source_choice == "2":
        symbol = _ask("CSV file path")
        return "csv", symbol, "", "", {}

    if source_choice == "3":
        env = _load_env()

        print("\n  MT5 credentials (.env values shown as defaults):")
        login    = _ask("Login (account number)", env.get("MT5_LOGIN", ""))
        password = _ask("Password",               env.get("MT5_PASSWORD", ""))
        server   = _ask("Server",                  env.get("MT5_SERVER", ""))
        path     = _ask("Terminal path (leave blank for auto)", env.get("MT5_PATH", ""))
        timeout  = _ask("Timeout ms",              env.get("MT5_TIMEOUT", "60000"))

        save = _ask("Save these credentials to .env? (y/n)", "n")
        if save.lower() in ("y", "yes"):
            _save_env({
                "MT5_LOGIN":    login,
                "MT5_PASSWORD": password,
                "MT5_SERVER":   server,
                "MT5_PATH":     path,
                "MT5_TIMEOUT":  timeout,
            })
            print("  Credentials saved to .env")

        symbol    = _ask("Symbol", "BTCUSD")
        timeframe = _ask("Timeframe (M1 M5 H1 H4 D1 …)", "H1")
        period    = _ask("Bar count", "2000")

        mt5_creds = {
            "login":    int(login) if login.isdigit() else None,
            "password": password or None,
            "server":   server or None,
            "path":     path or None,
            "timeout":  int(timeout) if timeout.isdigit() else 60000,
        }
        return "mt5", symbol, timeframe, period, mt5_creds

    # Yahoo Finance
    symbol    = _ask("Symbol (e.g. BTC-USD, AAPL, EURUSD=X)", "BTC-USD")
    timeframe = _ask("Timeframe (M1 M5 M15 M30 H1 H4 D1 W1)", "H1")
    period    = _ask("Period (e.g. 7d 60d 1y 2y 3y)", "60d")
    return "yahoo", symbol, timeframe, period, {}


def ask_backtest_config() -> tuple[float, float]:
    """Asks for initial capital and commission."""
    print("\n  Backtest configuration:")
    capital    = float(_ask("Initial capital", "10000"))
    commission = float(_ask("Commission (e.g. 0.0001)", "0.0001"))
    return capital, commission


# ──────────────────────────────────────────────────────────────────────────────
# Data loaders
# ──────────────────────────────────────────────────────────────────────────────

def load_data(source: str, symbol: str, timeframe: str, period: str, mt5_creds: dict = {}):
    if source == "yahoo":
        from data.yahoo_loader import YahooLoader
        print(f"\n  Loading {symbol} {timeframe} from Yahoo Finance (period={period})...")
        return YahooLoader().load(symbol, timeframe=timeframe, period=period)

    if source == "csv":
        from data.csv_loader import CSVLoader
        print(f"\n  Loading data from CSV: {symbol}...")
        return CSVLoader().load(symbol)

    if source == "mt5":
        from data.mt5_loader import MT5Loader
        loader = MT5Loader()
        print(f"\n  Connecting to MT5 ({mt5_creds.get('server', 'auto')})...")
        loader.connect(
            login=mt5_creds.get("login"),
            password=mt5_creds.get("password"),
            server=mt5_creds.get("server"),
            path=mt5_creds.get("path"),
        )
        print(f"  Loading {symbol} {timeframe} (count={period})...")
        data = loader.load(symbol, timeframe=timeframe, count=int(period))
        loader.disconnect()
        return data

    raise ValueError(f"Unknown source: {source}")


# ──────────────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("  TRADING BACKTESTER")
    print("=" * 60)

    # 1. Discover strategies
    strategies = discover_strategies()
    if not strategies:
        print("[ERROR] No strategies found in the strategies/ folder.")
        sys.exit(1)

    names = list(strategies.keys())
    print("\n  Available strategies:")
    for i, name in enumerate(names, 1):
        print(f"    {i}. {name}")

    # 2. Ask which strategy
    choice = _ask("\nSelect strategy number", "1")
    try:
        idx = int(choice) - 1
        if not (0 <= idx < len(names)):
            raise ValueError
    except ValueError:
        print("[ERROR] Invalid selection.")
        sys.exit(1)

    strategy_name  = names[idx]
    strategy_class = strategies[strategy_name]
    print(f"\n  Selected: {strategy_name}")

    # 3. Strategy parameters
    params = ask_strategy_params(strategy_class)

    # 4. Data configuration
    source, symbol, timeframe, period, mt5_creds = ask_data_config()

    # 5. Backtest configuration
    capital, commission = ask_backtest_config()

    # 6. Load data
    data = load_data(source, symbol, timeframe, period, mt5_creds)
    print(f"  {len(data)} bars loaded — {data.index[0]}  →  {data.index[-1]}")

    # 7. Run backtest
    print("\n" + "=" * 60)
    print(f"  BACKTEST — {strategy_name}")
    print("=" * 60)

    strategy = strategy_class(**params)
    bt       = Backtester(initial_capital=capital, commission=commission)
    result   = bt.run(strategy, data, symbol=symbol, timeframe=timeframe)

    print_report(result)

    # 8. Generate & open HTML report
    reports_dir = os.path.join(os.path.dirname(__file__), "reports_output")
    os.makedirs(reports_dir, exist_ok=True)

    safe_name = strategy_name.lower().replace(" ", "_")
    html_path = os.path.join(reports_dir, f"backtest_{safe_name}.html")
    generate_html_report(result, output_path=html_path)

    print(f"\n  Report saved to: {html_path}")
    webbrowser.open(html_path)
