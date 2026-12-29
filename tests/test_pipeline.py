import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import zipfile
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd
from demo_data import create_demo, export_csv
from main import transform
from transform import clean_data, calculate_indicators

ROOT = Path(__file__).resolve().parents[1]


class PipelineTests(unittest.TestCase):
    def test_demo_determinism(self):
        pd.testing.assert_frame_equal(create_demo(), create_demo())
        df = transform(create_demo())
        self.assertEqual(len(df), 240)
        self.assertEqual(df.Date.dt.tz, None)
        self.assertFalse(df.duplicated(["Symbol", "Date"]).any())
        self.assertEqual(df.RSI_14.first_valid_index(), 14)
        self.assertEqual(df.MACD.first_valid_index(), 25)
        self.assertEqual(df.MACD_Signal.first_valid_index(), 33)
        self.assertEqual(df.Market_Trend.isna().sum(), 33)
        self.assertTrue(df.RSI_14.dropna().between(0, 100).all())
        self.assertTrue(np.allclose(df.MACD_Histogram.dropna(),
                         (df.MACD - df.MACD_Signal).dropna()))

    def test_invalid_duplicate_cannot_erase_valid_bar(self):
        raw = create_demo().head(4)
        duplicate = raw.iloc[[0]].copy()
        duplicate["High"] = -1
        invalid = raw.iloc[[1]].copy()
        invalid["Date"] = "not a date"
        negative = raw.iloc[[2]].copy()
        negative["Volume"] = -1
        result = clean_data(pd.concat([raw, duplicate, invalid, negative], ignore_index=True))
        self.assertEqual(len(result), 4)

    def test_flat_and_rising_rsi(self):
        df = create_demo().head(50)
        for price, expected in [(np.full(50, 100.), 50), (np.arange(50)+100., 100)]:
            df["Close"] = price
            self.assertTrue((calculate_indicators(df).RSI_14.dropna() == expected).all())

    def test_indicators_are_per_symbol(self):
        raw = create_demo()
        another = raw.assign(Symbol="SECOND")
        both = transform(pd.concat([raw, another], ignore_index=True))
        for _, group in both.groupby("Symbol"):
            self.assertEqual(group.RSI_14.isna().sum(), 14)
            self.assertEqual(group.Market_Trend.isna().sum(), 33)

    def test_empty_rejected(self):
        with self.assertRaises(ValueError):
            transform(create_demo().iloc[:0])

    def test_checked_in_demo_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            export_csv(transform(create_demo()), tmp,
                       ("DEMO", "Synthetic demonstration (not a traded asset)", "USD"))
            for name in ("Asset.csv", "FinancialData.csv"):
                self.assertEqual((Path(tmp)/name).read_bytes(), (ROOT/"demo"/name).read_bytes())

    def test_sql_parameter_mapping_and_transaction(self):
        from load import load_data
        df = transform(create_demo().head(40)).assign(Symbol="AAPL")
        conn = MagicMock()
        with patch("load.get_connection", return_value=conn):
            load_data(df)
        query, records = conn.cursor.return_value.executemany.call_args.args
        self.assertIn("MERGE dbo.FinancialData WITH (HOLDLOCK)", query)
        self.assertEqual(len(records), 40)
        self.assertEqual(len(records[0]), 12)
        self.assertEqual(records[0][0], "AAPL")
        self.assertIsNone(records[0][7])
        self.assertIsNone(records[0][11])
        conn.commit.assert_called_once()
        conn.close.assert_called_once()
        conn.rollback.assert_not_called()

    def test_sql_rollback_on_error(self):
        from load import load_data
        df = transform(create_demo().head(40)).assign(Symbol="AAPL")
        conn = MagicMock()
        conn.cursor.return_value.executemany.side_effect = RuntimeError("simulated database error")
        with patch("load.get_connection", return_value=conn), self.assertRaises(RuntimeError):
            load_data(df)
        conn.rollback.assert_called_once()
        conn.close.assert_called_once()
        conn.commit.assert_not_called()

    def test_template_and_report(self):
        with zipfile.ZipFile(ROOT/"powerbi/Financial_Market_Analytics_Template.pbit") as z:
            self.assertIsNone(z.testzip())
            self.assertNotIn("DataModel", z.namelist())
            manifest = ET.fromstring(z.read("[Content_Types].xml"))
            overrides = {
                e.attrib["PartName"]: e.attrib["ContentType"]
                for e in manifest
                if e.tag.endswith("}Override")
            }
            self.assertEqual(overrides.get("/DataModelSchema"), "application/json")
            self.assertNotIn("/DataModel", overrides)
            self.assertNotIn("/SecurityBindings", overrides)
            for part in overrides:
                self.assertIn(part.lstrip("/"), z.namelist())
            schema = z.read("DataModelSchema")
            self.assertTrue(schema.startswith(b"{\x00"), "Model JSON must be BOM-free UTF-16LE")
            model = json.loads(schema.decode("utf-16-le"))["model"]
            self.assertEqual(sum(len(t.get("measures", [])) for t in model["tables"]), 25)
            self.assertEqual(len(model["relationships"]), 1)
            layout = json.loads(z.read("Report/Layout").decode("utf-16-le").lstrip("\ufeff"))
            self.assertEqual(len(layout["sections"]), 4)
            self.assertNotIn("2026-08-31", json.dumps(layout))
            slicer_pages = []
            for page in layout["sections"]:
                for visual in page["visualContainers"]:
                    config = json.loads(visual["config"])["singleVisual"]
                    if config["visualType"] != "slicer":
                        continue
                    if not any(p.get("queryRef") == "FinancialData.Date"
                               for p in config["projections"]["Values"]):
                        continue
                    slicer_pages.append(page["displayName"])
                    objects = [config.get("objects", {}),
                               json.loads(visual["dataTransforms"]).get("objects", {})]
                    for obj in objects:
                        for item in obj.get("data", []):
                            properties = item.get("properties", {})
                            self.assertNotIn("startDate", properties)
                            self.assertNotIn("endDate", properties)
                        for item in obj.get("general", []):
                            self.assertNotIn("filter", item.get("properties", {}))
                    self.assertEqual(json.loads(visual.get("filters", "[]")), [])
            self.assertCountEqual(slicer_pages, ["Market Overview", "Price & Volume"])
        report = (ROOT/"reports/Synthetic_Market_Analytics_Report.html").read_text(encoding="utf-8")
        data = json.loads(report.split("const D = ", 1)[1].split(";", 1)[0])
        self.assertEqual(len(data), 240)
        csv_data = pd.read_csv(ROOT/"demo/FinancialData.csv")
        for row, demo in zip(data, csv_data.itertuples(index=False)):
            self.assertEqual(row["t"], demo.Date[:16])
            self.assertAlmostEqual(row["c"], demo.Close, places=7)
            self.assertEqual(row["v"], demo.Volume)
        self.assertIn("OFFLINE DEMO", report)
        self.assertNotIn("2026-09-25", report)


if __name__ == "__main__":
    unittest.main()
