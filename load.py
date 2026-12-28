import os
import pandas as pd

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
        timeout=30
    )

    return connection



def load_data(df):

    print("Loading financial data into SQL Server...")

    if df.empty:
        raise ValueError("Cannot load an empty dataset")

    if df.duplicated(["Symbol", "Date"]).any():
        raise ValueError("Duplicate business keys cannot be loaded")
    merge_query = """
    MERGE dbo.FinancialData WITH (HOLDLOCK) AS Target

    USING (
        SELECT
            ? AS Symbol,
            ? AS [Date],
            ? AS [Open],
            ? AS High,
            ? AS Low,
            ? AS [Close],
            ? AS Volume,
            ? AS RSI_14,
            ? AS MACD,
            ? AS MACD_Signal,
            ? AS MACD_Histogram,
            ? AS Market_Trend
    ) AS Source

    ON Target.Symbol = Source.Symbol
    AND Target.[Date] = Source.[Date]

    WHEN MATCHED THEN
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

    def nullable_float(value):
        return None if pd.isna(value) else float(value)

    records = []

    for row in df.itertuples(index=False):

        records.append((
            str(row.Symbol),
            row.Date.to_pydatetime(),
            float(row.Open),
            float(row.High),
            float(row.Low),
            float(row.Close),
            int(row.Volume),
            nullable_float(row.RSI_14),
            nullable_float(row.MACD),
            nullable_float(row.MACD_Signal),
            nullable_float(row.MACD_Histogram),
            None if pd.isna(row.Market_Trend)
            else str(row.Market_Trend)
        ))

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.executemany(merge_query, records)

        connection.commit()

        print(f"Successfully processed {len(records)} rows")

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
