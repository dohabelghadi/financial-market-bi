"""Regression tests for the live history-aware path, using fictional data only."""
from decimal import Decimal
import unittest
from unittest.mock import MagicMock, patch

import pandas as pd

from demo_data import create_demo
from incremental import RAW_COLUMNS, normalize_live_bars, prepare_incremental
from load import load_live_data

INDICATORS = ["RSI_14", "MACD", "MACD_Signal", "MACD_Histogram", "Market_Trend"]


def empty_history():
    return pd.DataFrame(columns=RAW_COLUMNS)


class IncrementalTests(unittest.TestCase):
    def setUp(self):
        # AAPL is only a key for SQL mocking; the observations are fictional.
        self.raw = create_demo().assign(Symbol="AAPL")

    def test_first_load_and_overlapping_window_equal_one_pass(self):
        first = prepare_incremental(empty_history(), self.raw.iloc[:150])
        rolling = prepare_incremental(first[RAW_COLUMNS], self.raw.iloc[80:])
        expected = prepare_incremental(empty_history(), self.raw)
        pd.testing.assert_frame_equal(rolling, expected)
        pd.testing.assert_frame_equal(
            rolling.iloc[:150][INDICATORS].reset_index(drop=True),
            first[INDICATORS],
        )
        self.assertEqual(rolling.RSI_14.first_valid_index(), 14)
        self.assertEqual(rolling.MACD_Signal.first_valid_index(), 33)
        self.assertFalse(rolling.duplicated(["Symbol", "Date"]).any())

    def test_revised_bar_recomputes_following_indicators(self):
        original = prepare_incremental(empty_history(), self.raw)
        revised = self.raw.iloc[80:].copy()
        revised.loc[100, "Close"] += 0.05
        revised.loc[100, "High"] = max(revised.loc[100, "High"], revised.loc[100, "Close"])
        actual = prepare_incremental(original[RAW_COLUMNS], revised)
        expected = prepare_incremental(
            empty_history(), pd.concat([self.raw.iloc[:80], revised], ignore_index=True)
        )
        pd.testing.assert_frame_equal(actual, expected)
        pd.testing.assert_frame_equal(actual.iloc[:100][INDICATORS], original.iloc[:100][INDICATORS])
        self.assertNotEqual(actual.loc[101, "MACD"], original.loc[101, "MACD"])

    def test_invalid_overlapping_revision_cannot_erase_stored_bar(self):
        original = prepare_incremental(empty_history(), self.raw)
        invalid = self.raw.iloc[80:120].copy()
        invalid.loc[90, "High"] = -1
        actual = prepare_incremental(original[RAW_COLUMNS], invalid)
        pd.testing.assert_frame_equal(actual, original)

    def test_empty_or_invalid_batch_does_not_replace_history(self):
        original = prepare_incremental(empty_history(), self.raw)
        with self.assertRaises(ValueError):
            prepare_incremental(original[RAW_COLUMNS], self.raw.iloc[:0])
        with self.assertRaises(ValueError):
            prepare_incremental(original[RAW_COLUMNS], self.raw.assign(Volume=-1))

    def test_database_round_trip_precision_is_stable(self):
        more_precise = self.raw.copy()
        more_precise.loc[:, ["Open", "High", "Low", "Close"]] += 0.00000037
        first = prepare_incremental(empty_history(), more_precise)
        stored = first[RAW_COLUMNS].copy()
        for col in ["Open", "High", "Low", "Close"]:
            stored[col] = stored[col].map(lambda v: Decimal(f"{v:.6f}"))
        second = prepare_incremental(stored, more_precise.iloc[80:])
        pd.testing.assert_frame_equal(first, second)

    def test_subsecond_grain_rejected(self):
        sample = self.raw.head(4).copy()
        sample["Date"] += pd.Timedelta(milliseconds=500)
        with self.assertRaisesRegex(ValueError, "Sub-second"):
            normalize_live_bars(sample)

    def test_sql_reconciliation_reads_and_writes_one_transaction(self):
        history = normalize_live_bars(self.raw.iloc[:150])
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchall.return_value = list(history.itertuples(index=False, name=None))
        with patch("load.get_connection", return_value=conn):
            actual = load_live_data(self.raw.iloc[80:])
        expected = prepare_incremental(empty_history(), self.raw)
        pd.testing.assert_frame_equal(actual, expected)
        select, symbol = cursor.execute.call_args.args
        self.assertIn("UPDLOCK, HOLDLOCK", select)
        self.assertEqual(symbol, "AAPL")
        merge, records = cursor.executemany.call_args.args
        self.assertIn("WHEN MATCHED AND EXISTS", merge)
        self.assertIn("EXCEPT", merge)
        self.assertIn("CAST(? AS DECIMAL(18,6))", merge)
        self.assertNotIn("DELETE", merge)
        self.assertEqual(len(records), 240)
        self.assertIsInstance(records[0][2], Decimal)
        self.assertIsNone(records[0][7])
        self.assertIsNotNone(records[80][7])
        self.assertEqual([call[0] for call in cursor.method_calls],
                         ["execute", "fetchall", "executemany"])
        conn.commit.assert_called_once()
        conn.rollback.assert_not_called()
        conn.close.assert_called_once()

    def test_sql_failure_rolls_back_and_releases_connection(self):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchall.return_value = []
        cursor.executemany.side_effect = RuntimeError("simulated database error")
        with patch("load.get_connection", return_value=conn), self.assertRaises(RuntimeError):
            load_live_data(self.raw)
        conn.commit.assert_not_called()
        conn.rollback.assert_called_once()
        conn.close.assert_called_once()

    def test_cli_routes_live_sql_through_history_aware_loader(self):
        from main import main
        expected = prepare_incremental(empty_history(), self.raw)
        with (
            patch("sys.argv", ["main.py", "--live", "--load-sql"]),
            patch("extract.extract_data", return_value=self.raw) as extract,
            patch("load.load_live_data", return_value=expected) as load,
            patch("main.export_csv") as export,
        ):
            main()
        extract.assert_called_once_with(symbol="AAPL", period="60d", interval="1h")
        self.assertIs(load.call_args.args[0], self.raw)
        self.assertIs(export.call_args.args[0], expected)
        self.assertTrue(export.call_args.kwargs["live"])

    def test_live_sql_rejects_synthetic_symbol_before_connecting(self):
        with patch("load.get_connection") as connect, self.assertRaises(ValueError):
            load_live_data(create_demo())
        connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
