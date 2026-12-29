"""Deterministic synthetic OHLCV fixture; never query a real market."""
from pathlib import Path
import numpy as np
import pandas as pd


def create_demo():
    rng = np.random.default_rng(42)
    # Fictional hourly timestamps, not exchange-session data.
    n = 240
    trend = np.sin(np.arange(n) / 13) * 0.45 + np.sin(np.arange(n) / 37) * 0.28
    close = np.round(100 + np.cumsum(trend + rng.normal(0, 0.7, n)), 4)
    open_ = np.round(np.r_[100., close[:-1]] + rng.normal(0, 0.25, n), 4)
    high = np.round(np.maximum(open_, close) + rng.uniform(0.1, 1.4, n), 4)
    low = np.round(np.minimum(open_, close) - rng.uniform(0.1, 1.4, n), 4)
    return pd.DataFrame({"Symbol": "DEMO",
                         "Date": pd.date_range("2025-01-01", periods=n, freq="h", tz="UTC"),
                         "Open": open_, "High": high, "Low": low, "Close": close,
                         "Volume": rng.integers(500_000, 3_000_000, n)})


def export_csv(df, folder, asset, *, live=False):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    exported = df.copy()
    # UpdatedAt means export timestamp for CSV, not a SQL commit time.
    exported["UpdatedAt"] = (pd.Timestamp.now(tz="UTC").tz_localize(None).floor("s")
                              if live else pd.Timestamp("2025-01-11"))
    pd.DataFrame([(1, *asset)], columns=["AssetID", "Symbol", "AssetName", "Currency"]).to_csv(
        folder / "Asset.csv", index=False, lineterminator="\n")
    exported.to_csv(folder / "FinancialData.csv", index=False, date_format="%Y-%m-%d %H:%M:%S",
                    float_format="%.8f", lineterminator="\n")
