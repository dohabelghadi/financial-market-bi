"""History-aware indicator recomputation for the live SQL pipeline.

The stored OHLCV series is the durable context; overlapping provider downloads
are revisions, not independent indicator windows. Public demo mode is unchanged.
"""
import pandas as pd

from transform import clean_data, calculate_indicators, classify_market_trend

RAW_COLUMNS = ["Symbol", "Date", "Open", "High", "Low", "Close", "Volume"]
PRICE_COLUMNS = ["Open", "High", "Low", "Close"]


def normalize_live_bars(raw):
    """Use the database's six-decimal price and whole-second timestamp grain."""
    bars = clean_data(raw.loc[:, RAW_COLUMNS])
    if bars.empty:
        return bars
    # Normalize before calculating indicators so a SQL round trip does not
    # alter the numerical starting series on the next download.
    bars[PRICE_COLUMNS] = bars[PRICE_COLUMNS].astype(float).round(6)
    if not bars["Date"].eq(bars["Date"].dt.floor("s")).all():
        raise ValueError("Sub-second timestamps are incompatible with the SQL data contract")
    checked = clean_data(bars)
    if len(checked) != len(bars):
        raise ValueError("Price rounding produced invalid observations")
    return checked


def prepare_incremental(history, incoming):
    """Recompute from the full stored series, with valid incoming bars winning.

    History is never dropped simply because the current provider window moved.
    The returned frame is the complete canonical series for the supplied symbols.
    """
    fresh = normalize_live_bars(incoming)
    if fresh.empty:
        raise ValueError("No valid incoming observations; history will not be modified")

    if history.empty:
        combined = fresh
    else:
        prior = normalize_live_bars(history)
        if len(prior) != len(history):
            raise ValueError("Stored history violates the raw data contract")
        if not set(prior["Symbol"]).issubset(set(fresh["Symbol"])):
            raise ValueError("History contains a symbol outside the incoming batch")
        combined = pd.concat([prior, fresh], ignore_index=True)
        combined = combined.drop_duplicates(["Symbol", "Date"], keep="last")
        combined = combined.sort_values(["Symbol", "Date"]).reset_index(drop=True)

    return classify_market_trend(calculate_indicators(combined))
