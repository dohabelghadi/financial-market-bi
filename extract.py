import time


def extract_data(
    symbol="AAPL",
    period="60d",
    interval="1h",
    max_retries=5
):

    import yfinance as yf

    for attempt in range(1, max_retries + 1):

        try:

            print(
                f"Extracting {symbol} "
                f"(Attempt {attempt}/{max_retries})..."
            )

            ticker = yf.Ticker(symbol)

            df = ticker.history(
                period=period,
                interval=interval,
                auto_adjust=False,
                timeout=30
            )

            if df.empty:
                raise ValueError("Empty dataset received")

            df = df.reset_index()

            df = df.rename(
                columns={"Datetime": "Date"}
            )

            df = df[
                ["Date", "Open", "High",
                 "Low", "Close", "Volume"]
            ].copy()

            df.insert(0, "Symbol", symbol)

            print(f"Extraction successful: {len(df)} rows")

            return df

        except Exception as e:

            print(f"Extraction failed: {e}")

            if attempt < max_retries:
                print("Retrying in 5 seconds...")
                time.sleep(5)

    raise RuntimeError(
        f"Failed to extract {symbol} after "
        f"{max_retries} attempts."
    )


if __name__ == "__main__":

    df = extract_data()

    print("\nFirst 5 rows:")
    print(df.head())

    print("\nDataset information:")
    df.info()

    print("\nMissing values:")
    print(df.isnull().sum())

    print("\nDuplicated rows:")
    print(df.duplicated(
        subset=["Symbol", "Date"]
    ).sum())
