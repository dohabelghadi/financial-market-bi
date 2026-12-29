import os
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd

from incremental import RAW_COLUMNS, normalize_live_bars, prepare_incremental

from pathlib import Path


def get_connection():

    import pyodbc
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).with_name(".env"))

    server = os.getenv("DB_SERVER")
    database = os.getenv("DB_NAME")
    driver = os.getenv("DB_DRIVER")

    # Validate environment variables
    if not all([server, database, driver]):
        raise ValueError(
            "Missing database configuration in .env"
        )

    # Validate ODBC driver
    if driver not in pyodbc.drivers():
        raise ValueError(
            f"ODBC driver not found: {driver}"
        )

    connection_string = (
        f"DRIVER={{{driver}}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
        "Encrypt=yes;"
        f"TrustServerCertificate={'yes' if os.getenv('DB_TRUST_SERVER_CERTIFICATE', 'no').lower() == 'yes' else 'no'};"
    )

    connection = pyodbc.connect(
        connection_string,
        timeout=30,
        autocommit=False
    )

    return connection



def _upsert(cursor, df):
    """Insert new bars and update only values that differ at SQL precision."""

    if df.empty:
        raise ValueError("Cannot load an empty dataset")

    if df.duplicated(["Symbol", "Date"]).any():
        raise ValueError("Duplicate business keys cannot be loaded")
    merge_query = """
    MERGE dbo.FinancialData WITH (HOLDLOCK) AS Target

    USING (
        SELECT
            CAST(? AS VARCHAR(20)) AS Symbol,
            CAST(? AS DATETIME2(0)) AS [Date],
            CAST(? AS DECIMAL(18,6)) AS [Open],
            CAST(? AS DECIMAL(18,6)) AS High,
            CAST(? AS DECIMAL(18,6)) AS Low,
            CAST(? AS DECIMAL(18,6)) AS [Close],
            CAST(? AS BIGINT) AS Volume,
            CAST(? AS DECIMAL(10,6)) AS RSI_14,
            CAST(? AS DECIMAL(18,8)) AS MACD,
            CAST(? AS DECIMAL(18,8)) AS MACD_Signal,
            CAST(? AS DECIMAL(18,8)) AS MACD_Histogram,
            CAST(? AS VARCHAR(10)) AS Market_Trend
    ) AS Source

    ON Target.Symbol = Source.Symbol
    AND Target.[Date] = Source.[Date]

    -- EXCEPT is NULL-safe: identical NULL indicators do not trigger updates.
    WHEN MATCHED AND EXISTS (
        SELECT Source.[Open], Source.High, Source.Low, Source.[Close],
               Source.Volume, Source.RSI_14, Source.MACD, Source.MACD_Signal,
               Source.MACD_Histogram, Source.Market_Trend
        EXCEPT
        SELECT Target.[Open], Target.High, Target.Low, Target.[Close],
               Target.Volume, Target.RSI_14, Target.MACD, Target.MACD_Signal,
               Target.MACD_Histogram, Target.Market_Trend
    ) THEN
        UPDATE SET
            Target.[Open] = Source.[Open],
            Target.High = Source.High,
            Target.Low = Source.Low,
            Target.[Close] = Source.[Close],
            Target.Volume = Source.Volume,
            Target.RSI_14 = Source.RSI_14,
            Target.MACD = Source.MACD,
            Target.MACD_Signal = Source.MACD_Signal,
            Target.MACD_Histogram = Source.MACD_Histogram,
            Target.Market_Trend = Source.Market_Trend,
            Target.UpdatedAt = SYSUTCDATETIME()

    WHEN NOT MATCHED THEN
        INSERT (
            Symbol, [Date], [Open], High, Low,
            [Close], Volume, RSI_14, MACD,
            MACD_Signal, MACD_Histogram,
            Market_Trend
        )
        VALUES (
            Source.Symbol, Source.[Date],
            Source.[Open], Source.High,
            Source.Low, Source.[Close],
            Source.Volume, Source.RSI_14,
            Source.MACD, Source.MACD_Signal,
            Source.MACD_Histogram,
            Source.Market_Trend
        );
    """

    def decimal_value(value, places):
        if pd.isna(value):
            return None
        return Decimal(str(value)).quantize(
            Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP
        )

    records = []

    for row in df.itertuples(index=False):

        records.append((
            str(row.Symbol),
            row.Date.to_pydatetime(),
            decimal_value(row.Open, 6),
            decimal_value(row.High, 6),
            decimal_value(row.Low, 6),
            decimal_value(row.Close, 6),
            int(row.Volume),
            decimal_value(row.RSI_14, 6),
            decimal_value(row.MACD, 8),
            decimal_value(row.MACD_Signal, 8),
            decimal_value(row.MACD_Histogram, 8),
            None if pd.isna(row.Market_Trend)
            else str(row.Market_Trend)
        ))

    cursor.executemany(merge_query, records)
    return len(records)


def load_data(df):
    """Low-level transactional upsert for an already transformed frame."""
    connection = get_connection()
    try:
        count = _upsert(connection.cursor(), df)
        connection.commit()
        print(f"Successfully submitted {count} rows (unchanged rows are not updated)")
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def load_live_data(raw, symbol="AAPL"):
    """Read stored raw bars, reconcile the incoming window and commit atomically.

    The read and MERGE use the same transaction and key-range locks so two
    cooperating executions cannot independently recalculate the same symbol's
    history from stale state. No DELETE or truncation is performed.
    """
    fresh = normalize_live_bars(raw)
    if fresh.empty:
        raise ValueError("No valid incoming observations; history will not be modified")
    if symbol != "AAPL" or set(fresh["Symbol"]) != {symbol}:
        raise ValueError("Live SQL mode supports only the configured AAPL asset")

    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT Symbol, [Date], [Open], High, Low, [Close], Volume
            FROM dbo.FinancialData WITH (UPDLOCK, HOLDLOCK)
            WHERE Symbol = ?
            ORDER BY [Date]
            """,
            symbol,
        )
        history = pd.DataFrame.from_records(
            [tuple(row) for row in cursor.fetchall()], columns=RAW_COLUMNS
        )
        result = prepare_incremental(history, fresh)
        count = _upsert(cursor, result)
        connection.commit()
        print(f"Incoming valid bars: {len(fresh)}; stored raw bars: {len(history)}")
        print(f"Reconciled {count} bars (only new or changed SQL values are written)")
        return result
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("SELECT DB_NAME()")

        database = cursor.fetchone()[0]

        print("Connection successful!")
        print(f"Connected database: {database}")

    finally:
        connection.close()
