"""Explicit offline demo or opt-in live financial ingestion."""
import argparse
from pathlib import Path
import time

from transform import clean_data, calculate_indicators, classify_market_trend
from demo_data import create_demo, export_csv


def transform(raw):
    cleaned = clean_data(raw)
    if cleaned.empty:
        raise ValueError("No valid observations after cleaning")
    return classify_market_trend(calculate_indicators(cleaned))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Fetch AAPL via Yahoo Finance")
    parser.add_argument("--load-sql", action="store_true", help="Upsert live observations into SQL Server")
    parser.add_argument("--period", default="60d", help="Live lookback accepted by the provider")
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "outputs")
    args = parser.parse_args()
    if args.load_sql and not args.live:
        parser.error("--load-sql requires --live; synthetic rows must not enter the live database")
    start = time.monotonic()
    if args.live:
        from extract import extract_data
        raw = extract_data(symbol="AAPL", period=args.period, interval="1h")
        asset = ("AAPL", "Apple Inc.", "USD")
        print("LIVE: provider observations; may be delayed or revised")
    else:
        raw = create_demo()
        asset = ("DEMO", "Synthetic demonstration (not a traded asset)", "USD")
        print("OFFLINE DEMO: generated fictional observations")
    if args.load_sql:
        from load import load_live_data
        result = load_live_data(raw)
    else:
        result = transform(raw)
    export_csv(result, args.output, asset, live=args.live)
    print(f"Processed rows: {len(result)}")
    print(f"Duration: {time.monotonic() - start:.2f} seconds")
    print(f"CSV output: {args.output.resolve()}")


if __name__ == "__main__":
    main()
