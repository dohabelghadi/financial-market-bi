# History-aware SQL processing

## Problem

The previous live SQL pipeline calculated recursive indicators separately on each overlapping provider window. When the window advanced, an otherwise unchanged stored bar could lose its RSI/MACD warm-up values or receive a differently initialized indicator.

## Updated contract

1. Validate the incoming OHLCV data and normalize prices to six decimal places and timestamps to UTC whole seconds.
2. In one non-autocommit SQL Server transaction, read retained raw AAPL bars with UPDLOCK/HOLDLOCK using the Symbol/Date primary index.
3. Reconcile existing and incoming bars by (Symbol, Date). Incoming valid values win, missing older bars are retained, and invalid incoming values cannot erase a valid stored observation.
4. Recompute RSI and MACD from the complete chronological series available in SQL, including any revisions to old observations. No attempt is made to invent missing historical bars.
5. Execute typed, parameterized MERGE statements with NULL-safe EXCEPT comparison. Unchanged SQL values do not qualify for UPDATE; new/changed rows are persisted. Commit once or roll back the transaction on failure.
6. Export the full reconciled result locally after successful commit. CSV export is not part of the SQL transaction.

Offline mode and live CSV-only mode (`--live` without `--load-sql`) remain independent of SQL. CSV-only mode has no persistent prior context. No new database columns or schema migration are required. First SQL load after the upgrade may update incorrect old indicator values; raw observations are not deleted.

## Verification

Run in the repository root:

```bat
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe main.py
```

The nine original tests plus ten regression tests exercise:

- initial and overlapping downloads compared with a single full-history calculation;
- unchanged indicator prefix, earlier warm-up protection and unique keys;
- changed historical prices and downstream indicator recomputation;
- invalid overlapping revisions and empty/invalid input batches;
- SQL decimal round-trip reproducibility and seconds-grain enforcement;
- parameterized history reading, NULL-safe MERGE condition, one-transaction commit and rollback through mocked connections;
- live CLI routing and rejection of a synthetic asset before connection.

The original deterministic demo CSV files, template structure, HTML report and archived metrics remain unchanged. Tests use fictional observations only. The SQL statement is checked structurally and its Python transaction behavior is exercised with mocks; these checks are **not** execution by a SQL Server engine.

## Follow-up on Windows

Before using the scheduler, test `main.py --live --load-sql` against an isolated, authorized SQL Server development database with permitted provider data and working credentials. Check that repeated identical inputs leave the same business keys, indicator values and UpdatedAt timestamps; provider revisions may legitimately update existing rows. Do not publish live exports. This full integration test, Power BI refresh and provider/session-specific bar finalization were not performed during the offline update.

## Scaling

This correctness-first design reads and recalculates the complete retained series. It submits row-wise MERGE statements even for unchanged observations, but the conditional update avoids unnecessary writes. A production-scale version could use staging, extraction watermarks, persisted recursive state and a bounded correction/rebuild policy. Concurrent use by other clients and actual SQL lock behavior need SQL Server integration testing.
