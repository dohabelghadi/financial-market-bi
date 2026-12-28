# Power BI deliverables

- `Financial_Market_Analytics_Template.pbit`: four-page CSV Import template, 25 DAX measures, one relationship. No embedded DataModel payload; DataFolder now uses a generic example path.
- `measures.dax`: measures and calculated column transcribed from the template.
- `import_queries.pq`: Asset and FinancialData queries. Create a Text parameter called DataFolder first.
- `Financial_Theme.json`: theme bundled in the source report template.

## CSV import (recommended)
Open the PBIT in Power BI Desktop and supply the absolute repository `demo` path. Switch to your private `outputs` directory after a live export if desired. The demo is synthetic and its UpdatedAt field is a fixed illustrative CSV export timestamp, not a database update.

## Recreate the live SQL DirectQuery model
The original PBIX is kept private. This is a manual setup guide, not a newly verified DirectQuery PBIX.

1. Initialize FinancialBI and run the live ETL.
2. In Power BI Desktop choose SQL Server, enter your server and FinancialBI, select DirectQuery, and use the integrated account with access.
3. Select dbo.Asset and dbo.FinancialData. Establish the one-to-many Asset.Symbol → FinancialData.Symbol relationship with single-direction filtering.
4. Recreate the DAX from measures.dax (only add the measures individually, not as one query), ensuring the report is filtered to a single asset.
5. For the Trading Day calculated column, if DirectQuery restrictions prevent the expression, expose the date as a SQL view (CAST([Date] AS date)) instead of the column expression.
6. Apply the theme and recreate the four report pages, or use the original private PBIX with its data source updated and refresh settings appropriate to your environment. Query refresh is not a push-streaming guarantee.

The portable template is Import mode. Automatic page refresh and DirectQuery behavior depend on your environment, and were not tested here.
