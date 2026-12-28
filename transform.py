import pandas as pd
import numpy as np



def clean_data(df):

    print("Cleaning financial data...")

    df = df.copy()
    initial_rows = len(df)
    df["Symbol"] = df["Symbol"].astype("string").str.strip().str.upper()
    df = df[df["Symbol"].fillna("").str.len().between(1, 20)]

    # 1. Standardize date to UTC
    df["Date"] = pd.to_datetime(
        df["Date"], utc=True, errors="coerce"
    ).dt.tz_localize(None)

    # 2. Convert numerical columns
    numeric_columns = [
        "Open", "High", "Low", "Close", "Volume"
    ]

    for col in numeric_columns:
        df[col] = pd.to_numeric(
            df[col], errors="coerce"
        )

    # 3. Replace infinite values
    df = df.replace([np.inf, -np.inf], np.nan)

    # 4. Remove missing values
    df = df.dropna(
        subset=["Symbol", "Date"] + numeric_columns
    )


    # 5. Validate financial values before deduplication
    df = df[
        (df["Open"] > 0) &
        (df["High"] > 0) &
        (df["Low"] > 0) &
        (df["Close"] > 0) &
        (df["Volume"] >= 0) &
        (df["Volume"] < 2**63) &
        (df["Volume"] % 1 == 0) &
        (df["High"] >= df["Low"]) &
        (df["High"] >= df["Open"]) &
        (df["High"] >= df["Close"]) &
        (df["Low"] <= df["Open"]) &
        (df["Low"] <= df["Close"])
    ]

    # 6. Keep the last valid observation for each business key
    df = df.drop_duplicates(subset=["Symbol", "Date"], keep="last")

    # 7. Sort chronologically
    df = df.sort_values(
        ["Symbol", "Date"]
    ).reset_index(drop=True)

    df["Volume"] = df["Volume"].astype("int64")

    print(f"Initial rows: {initial_rows}")
    print(f"Clean rows: {len(df)}")
    print(f"Removed rows: {initial_rows - len(df)}")

    return df


def calculate_indicators(df):

    print("Calculating financial indicators...")

    df = df.sort_values(["Symbol", "Date"]).reset_index(drop=True).copy()

    # ==========================================
    # 1. RSI (14 periods) - Wilder's method
    # ==========================================

    period = 14

    def calculate_rsi(close):

        delta = close.diff()

        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        # Initialize RSI using the first 14 changes
        avg_gain = gain.copy() * np.nan
        avg_loss = loss.copy() * np.nan

        if len(close) <= period:
            return avg_gain

        avg_gain.iloc[period] = gain.iloc[1:period+1].mean()
        avg_loss.iloc[period] = loss.iloc[1:period+1].mean()

        # Wilder's smoothing
        for i in range(period + 1, len(close)):

            avg_gain.iloc[i] = (
                avg_gain.iloc[i-1] * (period-1)
                + gain.iloc[i]
            ) / period

            avg_loss.iloc[i] = (
                avg_loss.iloc[i-1] * (period-1)
                + loss.iloc[i]
            ) / period

        rs = avg_gain / avg_loss

        rsi = 100 - (100 / (1 + rs))

        rsi = rsi.mask(
            (avg_loss == 0) & (avg_gain > 0), 100
        )

        rsi = rsi.mask(
            (avg_loss == 0) & (avg_gain == 0), 50
        )

        return rsi

    df["RSI_14"] = df.groupby("Symbol")["Close"].transform(
        calculate_rsi
    )

    # ==========================================
    # 2. Exponential Moving Averages
    # ==========================================

    ema_12 = df.groupby("Symbol")["Close"].transform(
        lambda x: x.ewm(
            span=12,
            adjust=False,
            min_periods=12
        ).mean()
    )

    ema_26 = df.groupby("Symbol")["Close"].transform(
        lambda x: x.ewm(
            span=26,
            adjust=False,
            min_periods=26
        ).mean()
    )

    # ==========================================
    # 3. MACD
    # ==========================================

    df["MACD"] = ema_12 - ema_26

    # ==========================================
    # 4. MACD Signal
    # ==========================================

    df["MACD_Signal"] = df.groupby("Symbol")["MACD"].transform(
        lambda x: x.ewm(
            span=9,
            adjust=False,
            min_periods=9
        ).mean()
    )

    # ==========================================
    # 5. MACD Histogram
    # ==========================================

    df["MACD_Histogram"] = (
        df["MACD"] - df["MACD_Signal"]
    )

    print("Financial indicators calculated successfully!")

    return df


def classify_market_trend(df):

    print("Classifying market trends...")

    df = df.copy()

    bullish = (
        (df["RSI_14"] > 50) &
        (df["MACD"] > df["MACD_Signal"])
    )

    bearish = (
        (df["RSI_14"] < 50) &
        (df["MACD"] < df["MACD_Signal"])
    )

    df["Market_Trend"] = np.select(
        [bullish, bearish],
        ["Bullish", "Bearish"],
        default="Neutral"
    )

    # Preserve missing trends when indicators
    # are not available yet
    missing = df[
        ["RSI_14", "MACD", "MACD_Signal"]
    ].isna().any(axis=1)

    df.loc[missing, "Market_Trend"] = None

    print("Market trends classified successfully!")

    return df


if __name__ == "__main__":

    from extract import extract_data

    # 1. Extract financial data
    raw_df = extract_data()

    # 2. Clean financial data
    clean_df = clean_data(raw_df)

    # 3. Calculate technical indicators
    indicators_df = calculate_indicators(clean_df)

    # 4. Classify market trends
    final_df = classify_market_trend(indicators_df)

    print("\nLast 10 observations:")
    print(final_df.tail(10).to_string(index=False))

    print("\nDataset shape:")
    print(final_df.shape)

    print("\nMissing values:")
    print(final_df.isnull().sum())

    print("\nMarket trend distribution:")
    print(final_df["Market_Trend"].value_counts(dropna=False))

    print("\nMarket trend percentages:")
    print(
        final_df["Market_Trend"]
        .value_counts(normalize=True)
        .mul(100)
        .round(2)
    )
