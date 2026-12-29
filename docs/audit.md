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

## Power BI template encoding compatibility

Following a confirmed Power BI Desktop JSON import issue in a separate portfolio template, inspection identified the same UTF-16LE byte-order mark at the beginning of Financial Market BI's DataModelSchema member. Only that BOM was removed; the model JSON, all other PBIT members, original 25 measures, report pages and synthetic CSVs are preserved. The offline test now requires BOM-free UTF-16LE model JSON. Desktop import and refresh remain pending for this project.

## Power BI template package registration

A Windows opening attempt displayed all report visuals with unresolved field errors and no usable refresh command. Inspection found that the template package manifest still declared the removed `/DataModel` and `/SecurityBindings` parts, while the CSV Import model was stored in the undeclared `/DataModelSchema` part. The manifest now registers the actual schema as application/json and removes the obsolete overrides. The model JSON, report layout, measures, themes and demo data remain byte-identical to the encoding-fixed version. Offline tests now verify these manifest invariants. Structural checks cannot prove Desktop rendering or refresh; Windows validation is still required.

## Power BI date slicer portability

After the manifest repair, a Windows opening attempt resolved the model and rendered the Technical Analysis page. Its latest RSI (15.5), MACD (-2.986), signal (-2.604), histogram (-0.382) and Bearish classification matched the synthetic CSV after display rounding. Price & Volume remained blank because its original date slicer contained a persisted August 31, 2026 selection, outside the January 1–10, 2025 demo interval. That saved selection was removed from the layout configuration, transformation metadata and nine affected visual queries; the date slicer itself remains. Offline regression checks require both date slicers to have no fixed start, end or selection filter and the obsolete date to be absent from the layout. Final Desktop validation of all four pages remains pending.
