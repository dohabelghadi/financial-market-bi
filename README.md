# Financial Market BI — Automated Market Analytics

**Python ETL · SQL Server · Technical indicators · Power BI**

An end-to-end business intelligence workflow that ingests hourly market observations, validates and transforms them, computes technical indicators, persists them in a relational database, and serves analytical reports. The original coursework monitored Apple (AAPL) using Yahoo Finance; the public edition includes a reproducible, offline synthetic fixture instead of redistributing real market prices.

**Portfolio maintainer:** Doha Belghadi

[![Verify offline pipeline](https://img.shields.io/badge/verification-offline%20tests-277E70)](#validation-and-results)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)](#quick-start)
[![SQL Server](https://img.shields.io/badge/SQL%20Server-relational%20ETL-CC2927)](#live-mode)
[![Power BI](https://img.shields.io/badge/Power%20BI-4%20pages-F2C811)](#power-bi-report)

## Project at a glance

| Component | Details |
|---|---|
| Original data source | Yahoo Finance via yfinance, AAPL hourly unadjusted OHLCV |
| Processing | pandas, NumPy, UTC normalization, quality checks, per-symbol technical indicators |
| Persistence | SQL Server, two linked tables, composite business key and transactional MERGE |
| Automation | Windows Task Scheduler-compatible batch runner, execution logs, nonzero exit codes |
| Reporting | Portable Power BI template, 4 report pages, 25 DAX measures; standalone HTML report |
| Public demo | 240 deterministic fictional hourly rows, no API or SQL Server required |
| Historical execution evidence | 35 successful log entries and 2 failed entries; 436–444 processed rows per success |

## Problem and approach

Market observations arrive repeatedly and may contain revisions, duplicate timestamps, missing indicators or invalid price values. A reporting workflow needs a stable observation grain, explicit data-quality rules, repeatable load behavior and transparent analytical definitions.

This project separates market extraction from transformation, persistence and business reporting. An opt-in live run retrieves AAPL hourly bars, while the default offline mode provides a completely fictional series for reviewing the same processing logic without a network connection or database. Both modes share the transformation contract; synthetic rows are blocked from live SQL loading by the CLI.

The project implements descriptive, same-time analytics, **not** price forecasting, a trading strategy, an investment recommendation or a backtested financial model.

## Results preview

![Synthetic market analytics — generated from the public demo CSV](docs/demo-results.png)

The included [standalone HTML report](reports/Synthetic_Market_Analytics_Report.html) contains interactive tabs for all four analysis pages. Download the repository and open that file in a browser; GitHub's source-file preview is not the same as executing the HTML. The chart above is a generated overview of the same fictional fixture, not a Power BI screenshot.

## System architecture

![Detailed architecture](docs/architecture.png)

1. **Ingestion:** yfinance retrieves AAPL OHLCV observations in live mode; offline mode generates a deterministic DEMO series.
2. **Data-quality layer:** normalize timestamps to UTC, coerce numeric fields, reject invalid and incomplete rows, keep the last valid row per symbol/timestamp and sort chronologically.
3. **Feature engineering:** for live SQL loads, reconcile incoming bars with the stored OHLCV history before calculating RSI, MACD, signal, histogram and trend; offline mode uses only the fixture.
4. **Persistence:** live SQL loading uses a parameterized, change-aware MERGE in the same transaction as the history read; CSV export supports the portable report.
5. **Analytics:** Power BI imports CSV via a folder parameter, preserving the original relationships, measures and report layout. A separate live SQL DirectQuery configuration can be recreated from the original project design.
6. **Orchestration:** run the ETL batch manually or with Windows Task Scheduler; capture outcome and duration in local logs.

Editable diagram source: [architecture.dot](docs/architecture.dot).

## Data engineering

### Observation grain and data contract

One row represents one asset's OHLCV bar at a UTC timestamp.

| Field | Meaning |
|---|---|
| Symbol | Asset business key |
| Date | Bar timestamp, normalized to UTC and stored without a timezone offset |
| Open / High / Low / Close | Unadjusted prices; fictional in demo mode |
| Volume | Nonnegative integer trading volume; fictional in demo mode |
| RSI_14 | Relative strength index using Wilder smoothing |
| MACD | EMA-12 minus EMA-26 |
| MACD_Signal | EMA-9 of MACD |
| MACD_Histogram | MACD minus signal |
| Market_Trend | Rule-based bullish, bearish or neutral label, null during warm-up |
| UpdatedAt | SQL UTC write time in database; export timestamp in CSV mode (fixed for deterministic demo) |

Data quality includes positive prices, consistent high/low against opening and closing prices, valid timestamps, finite values and a unique composite business key. Volume must be integral and nonnegative. Invalid rows are removed rather than imputed.

### Relational model

![SQL Server relationship diagram](docs/data-model.png)

| Table | Purpose | Key |
|---|---|---|
| Asset | Descriptive asset metadata | AssetID primary key; Symbol unique |
| FinancialData | Hourly observations and engineered indicators | Symbol + Date composite primary key |

The fact table references Asset.Symbol. The relationship is one-to-many. The schema is initialized with AAPL; the fictional DEMO asset is intentionally not seeded into the live database.

### History-aware, repeatable SQL loads

The opt-in `--live --load-sql` path now reads the existing AAPL OHLCV series under key-range locks and combines it with the validated provider window. Valid incoming observations replace overlapping keys; earlier stored observations are retained. All indicators are recomputed from the reconciled history rather than initialized at the beginning of each rolling download. Prices use the database's six-decimal precision before calculation. An empty or invalid incoming batch fails without modifying the database.

The SQL MERGE matches on (Symbol, Date), inserts new rows and updates only rows with changed values (including NULL transitions) at the target column precision. Consequently, unchanged repeated inputs keep their earlier indicator values and do not intentionally change `UpdatedAt`; legitimate provider corrections may change indicators from the corrected observation onward. History read and write share one transaction, with rollback on failure. There is no deletion or truncation. Existing stored indicators may be corrected on the first history-aware run.

This design reprocesses the retained raw history for correctness, not constant-time incremental calculation. It cannot reconstruct observations that were never stored or returned by the provider. The schema is unchanged; the DDL remains re-runnable for compatible existing tables, not a migration framework. See [history-aware ETL verification](docs/history-aware-etl.md) for scope and tests.

## Technical analysis methodology

### Wilder RSI (14 observations of change)

Average gain and average loss are initialized from the first 14 price changes, then updated using Wilder's smoothing:

```
average_gain(t) = (13 * average_gain(t-1) + gain(t)) / 14
average_loss(t) = (13 * average_loss(t-1) + loss(t)) / 14
RSI = 100 - 100 / (1 + average_gain / average_loss)
```

For zero losses with positive gains, RSI is 100; for a flat series, RSI is 50. The first 14 rows have no RSI value.

### MACD (12, 26, 9)

```
MACD        = EMA(Close, 12) - EMA(Close, 26)
Signal line = EMA(MACD, 9)
Histogram   = MACD - Signal line
```

The implementation uses pandas exponential moving averages (`adjust=False`), with minimum periods 12, 26 and 9. The first MACD is at row index 25, the first signal at index 33 (zero-based).

### Market trend classification

| Rule | Label |
|---|---|
| RSI > 50 and MACD > signal | Bullish |
| RSI < 50 and MACD < signal | Bearish |
| Otherwise, when all indicators exist | Neutral |
| RSI, MACD or signal missing | Unclassified (null) |

These are descriptive indicator-based categories, not ground-truth market regimes or predictions. In particular, the method has no predictive accuracy claim.

## Power BI report

The [Power BI template](powerbi/Financial_Market_Analytics_Template.pbit) retains the design of the original report, including its four pages, Asset relationship and 25 measures. The original PBIX is not redistributed. The template uses CSV Import mode with the `DataFolder` text parameter, rather than a hard-coded personal path or live database dependency.

| Page | Analytical purpose |
|---|---|
| Market Overview | Latest close, latest observation, RSI, MACD, classification and trend mix |
| Price & Volume | Price extremes, average close, volume and time-series evolution |
| Technical Analysis | RSI series, MACD, signal, histogram and observation table |
| Market Trends | Classification distribution, trends across time and classified proportions |

The DAX contains measures for latest and previous close, price change, latest indicators, total and average volume, observed counts, price range, and trend counts/shares. Percentage denominators exclude rows without a trend label. The report is designed for one selected asset (the supplied demo contains exactly one); aggregating multiple assets' prices into one latest-price statistic would not be meaningful.

**Power BI Desktop setup**

1. Open `powerbi/Financial_Market_Analytics_Template.pbit`.
2. Enter the **absolute path to the repository's `demo` folder** for the DataFolder parameter (e.g. `D:\GitHub\financial-market-bi\demo`).
3. If Power BI requests access to the local CSV source, allow it after checking the folder; select the import/load option.
4. Inspect the four pages and confirm that the asset is DEMO and the total number of observations is 240 when unfiltered.
5. Save your personal PBIX locally; it is deliberately ignored by Git.

For a local real-data report, use the output directory of a live CLI run in the same DataFolder parameter, or recreate the SQL connection in DirectQuery mode following [powerbi/README.md](powerbi/README.md).

Sources: [DAX measures](powerbi/measures.dax), [Power Query M](powerbi/import_queries.pq), [theme](powerbi/Financial_Theme.json). The import paths in the template have been sanitized and its package structure inspected. Power BI Desktop must still be used to validate that it opens and refreshes successfully.

## Validation and results

### Historical ETL evidence (original coursework)

Execution statistics were extracted from the archived local ETL log. They describe the original implementation, **not** benchmark timings of this revised repository. Raw log contents and real market prices are intentionally not published.

| Metric | Archived observation |
|---|---:|
| Successful ETL entries | 35 |
| Failed ETL entries | 2 |
| Processed rows per successful run | 436–444 |
| Median successful duration | 45.76 s |
| Minimum / maximum successful duration | 25.04 / 639.63 s |
| Last recorded successful run | 443 rows in 36.19 s |

The log counts attempts, not necessarily distinct trading sessions. The processed row counts are the number of input rows sent to the upsert, not a count of newly inserted rows.

### Public offline verification

| Metric | Value |
|---|---:|
| Synthetic observations | 240 |
| Unique composite keys | 240 |
| Indicator warm-up / unclassified | 33 |
| Classified | 207 |
| Bullish / Bearish / Neutral | 68 / 83 / 56 |

The offline suite has 19 tests: nine original pipeline/artifact checks and ten history-aware regression checks, including rolling-window equivalence, provider revisions, invalid inputs, SQL precision round trips, mocked transaction behavior and CLI routing. The [machine-readable results](reports/verified-results.json) preserve the original publication evidence; see the [audit notes](docs/audit.md) and [history-aware ETL verification](docs/history-aware-etl.md) for the upgraded test scope.

The live Yahoo Finance request, actual SQL Server execution and Power BI rendering were not rerun during packaging. The HTML JavaScript passed a syntax check but browser rendering was unavailable. No current trading result or prediction quality is claimed.

## Quick start

**No SQL Server, API key or network data request is needed to run the included offline demo after dependencies are installed.** To inspect the static HTML snapshot, no Python installation is needed.

On Windows with Python 3.11 and the launcher:
```bat
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python main.py
```

Alternatively, double-click `run_demo.bat`. The program exports fresh fictional CSV files to `outputs/`; `demo/` contains the deterministic fixture already supplied. On other operating systems, use `python3 -m venv .venv` and the platform's activation command.

## Live mode

Prerequisites: SQL Server (local Express is sufficient), a compatible ODBC driver, Windows integrated authentication, database creation permissions and network access to the data provider. Live data access may fail depending on provider availability or policies.

1. Execute `database.sql` in SQL Server Management Studio to create the FinancialBI database and its tables.
2. Install live dependencies:
   ```bat
   .venv\Scripts\python.exe -m pip install -r requirements-live.txt
   copy .env.example .env
   ```
3. Edit the local `.env` to use the actual server instance and driver. The connection requests encryption and validates the certificate by default; for a trusted local self-signed development instance only, you may explicitly set `DB_TRUST_SERVER_CERTIFICATE=yes`.
4. Run:
   ```bat
   .venv\Scripts\python.exe main.py --live --load-sql
   ```
   With SQL, the CSV export contains the reconciled stored AAPL history rather than only the current provider window. To fetch and export locally without SQL, omit `--load-sql`; that mode computes window-local indicators. Default provider lookback is 60 days, configurable via `--period`. The original archived run requested 3 months. Provider limits and market availability may differ.
5. Confirm results:
   ```sql
   USE FinancialBI;
   SELECT COUNT(*) AS observations FROM dbo.FinancialData;
   SELECT TOP (10) * FROM dbo.FinancialData ORDER BY [Date] DESC;
   ```

Use real data for private analysis subject to the applicable provider terms. Do not commit live exports, PBIX snapshots, local connection strings or market-data reports.

### Scheduling

Configure Windows Task Scheduler with a trigger suitable for your local study, set program to the absolute path of `run_etl.bat` (or run it through `cmd.exe /c`), set Start in to the repository folder, use the Windows account authorized for SQL Server, and choose not to start a new instance if one is already running. The batch runner exits with the Python return code and appends timestamped logs under `logs/`. Do a manual successful run before scheduling. Scheduler registration is deliberately not automatic.

## Repository structure

```
financial-market-bi/
├── README.md
├── extract.py                     # Live OHLCV extraction with retries
├── transform.py                   # Validation, RSI, MACD, trend rules
├── incremental.py                 # Reconcile stored and incoming OHLCV history
├── load.py                        # Transactional, change-aware SQL MERGE
├── database.sql                   # Relational schema and AAPL seed
├── main.py                        # Offline/live CLI and export
├── demo_data.py                   # Reproducible synthetic fixture
├── demo/                          # Portable Asset and FinancialData CSV
├── powerbi/                       # PBIT, Power Query, DAX, theme
├── reports/                       # HTML demo and verified result JSON
├── docs/                          # Architecture, relational model, audit
├── tests/                         # Offline unit and artifact tests
├── tools/                         # Optional chart renderer
├── .github/workflows/verify.yml    # CI verification
├── .env.example                   # Configuration template
├── requirements.txt               # Offline dependencies
├── requirements-live.txt          # Additional ingestion / SQL dependencies
├── run_demo.bat                   # Windows demo verification
└── run_etl.bat                    # Opt-in Windows live scheduler runner
```

## Limitations and future work

- SQL mode now preserves the retained raw history across rolling windows. Historical corrections and gaps in the available source history may still change computed indicators. CSV-only live mode has no persistent history and remains window-local.
- Live hourly bars may be delayed, incomplete, revised or unavailable; holiday/session handling and finalized-bar checks are not implemented. The demo uses continuous fictional hours, not a trading calendar.
- SQL mode reads and recomputes the full retained series and submits row-wise MERGE operations via ODBC, with conditional updates for changed values. Batch staging, extraction watermarks and persisted recursive indicator state are future scaling improvements.
- The existing schema and report focus on one asset; multi-asset onboarding requires explicit metadata registration and asset-filtered measures.
- No cloud deployment, financial prediction, risk-adjusted return evaluation, production SLA or streaming guarantee is claimed.

## Data provenance and publication scope

Original coursework: AAPL market observations obtained using [yfinance](https://github.com/ranaroussi/yfinance) and Yahoo Finance. The public release excludes all actual scraped/downloaded market observations (including the original 440-row HTML snapshot), the original PBIX, the raw execution log, local environment files, unrelated Orion customer/product/time CSVs and the bundled virtual environment. The synthetic fixture (seed 42) and its HTML report are explicitly marked fictional. The original archive stays unchanged in private storage.

**Maintainer:** Doha Belghadi
