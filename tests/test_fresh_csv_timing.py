"""Use the same real GUI import regression in source tests and frozen smoke tests."""
import unittest

from app_workbench_selftest import check_fresh_csv_timing


class FreshCsvTimingTests(unittest.TestCase):
    def test_fresh_open_and_recovery_preserve_csv_clock_without_existing_settings(self):
        result = check_fresh_csv_timing()
        self.assertTrue(result['fresh_open'])
        self.assertTrue(result['workspace_restore'])
        self.assertTrue(result['fresh_open_after_restore'])
        self.assertTrue(result['source_preserved'])
        self.assertEqual(result['rows_per_recording'], 6)
        self.assertEqual(result['channels_per_recording'], 2)
        self.assertAlmostEqual(result['span_seconds'], .50075)
        self.assertEqual(result['formats'], ['bom_datetime', 'bom_split_datetime', 'numeric_calendar_clock', 'bom_chinese_time'])
        self.assertAlmostEqual(result['format_spans_seconds']['bom_chinese_time'], 120.201123)


if __name__ == '__main__':
    unittest.main()
