# Release audit

## Source inspection

The supplied TP3 archive contained a Financial_BI_Project with Python extract/transform/load scripts, SQL DDL, a Windows runner, historical logs, original PBIX and PBIT reports, an HTML market-price snapshot, an unrelated Orion CSV folder, a local .env and a bundled virtual environment. It was inspected without publishing its private material. The original archive remains unchanged.

The archive log contains 35 successful pipeline records and 2 failed records; the successful entries processed 436–444 observations, with a median recorded duration of 45.76 seconds. The HTML report contains 440 historical rows; its raw market data is deliberately excluded at the owner's request. Log measurements and HTML row counts refer to separate artifacts/snapshots.

## Changes for the public edition

- Kept and improved the Python ETL/indicator logic and original SQL schema; introduced offline-first CLI and a fixed-seed fixture.
- Moved optional live imports behind the explicit live run. Provided a minimal offline requirements file and separate live requirements.
- Added tolerant timestamp conversion, stronger OHLC/volume validation, and validation before deduplication.
- Defaulted live lookback to 60 days instead of the original 3mo; retained configurable lookback and the original retry strategy.
- Kept parameterized transaction/rollback MERGE, removed connection logging, made certificate trust opt-in and added duplicate-key validation.
- Made initial DDL re-runnable for compatible existing tables; strengthened OHLC constraints for newly created tables.
- Preserved the original four-page Power BI PBIT layout, two-table model, 25 measures and theme. Replaced its original machine-specific DataFolder with a generic example path and set English-US CSV conversion culture.
- Regenerated the original HTML visual layout with 240 synthetic observations. Retained historical non-price aggregate evidence separately.
- Excluded private PBIX, prior actual market-price HTML, .env, full raw logs, virtual environment and unrelated Orion files.

## Verification scope

The nine Python unittest cases and offline demo were executed in Python 3.12 with pandas 2.2.3 and NumPy 2.3.5. ZIP integrity, template tables/measure counts and HTML embedded synthetic observations were tested. At initial packaging, the Python 3.11 CI workflow had not yet run; it subsequently passed on GitHub before the history-aware update. The SQL loader parameter mapping, commit and rollback were tested using mock connections, not a real database. The HTML script passed Node syntax checking; a browser render was unavailable. No access to Windows, Power BI Desktop, SQL Server or Yahoo Finance was used for execution validation. The portable PBIT is structurally verified, not UI/render tested. Offline dependencies pin the versions tested here. Live dependencies are version ranges, not a fully locked environment; their installation and provider compatibility must be verified on the target machine.

The public charts and demo are not evidence of real market conditions.

## History-aware ETL update

The live SQL path now merges valid provider observations into the full retained raw series before recomputing indicators. The SQL read and conditional MERGE share one transaction; the existing DDL, fixture, historical report statistics and Power BI artifacts are unchanged. Live CSV-only mode remains window-local. CSV exports explicitly use LF line endings and the HTML test reads UTF-8 to support Windows as well as Linux.

All 19 offline tests passed in the update environment with Python 3.12, pandas 2.2.3 and NumPy 2.3.5. See [history-aware ETL verification](history-aware-etl.md) for the regression checks and limits. No live source request, actual SQL Server execution, scheduler execution or Power BI refresh was performed for this update.
