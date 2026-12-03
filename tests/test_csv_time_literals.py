"""Real instrument text wrappers must not turn timestamps into sample indexes."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from app_channel_store import ChannelStore
from app_data import extract_datetime_series, smart_read_file, timestamp_text
from app_ingestion import ingest, ingest_table, read_tables


class CsvTimeLiteralTests(unittest.TestCase):
    def test_bom_chinese_time_heading_preserves_irregular_clock_duplicates_and_gaps(self):
        stamps = ['2001-02-03 04:05:06.700', '2001-02-03 04:05:06.799',
                  '2001-02-03 04:05:06.799', '2001-02-03 04:05:06.901',
                  '2001-02-03 04:07:06.901', '2001-02-03 04:07:06.901123']
        seconds = [0, .099, .099, .201, 120.201, 120.201123]
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'device-state.csv'
            pd.DataFrame({'时间': stamps, 'Signal': [1, 2, 3, 4, 5, 6]}).to_csv(path, index=False, encoding='utf-8-sig')
            original = path.read_bytes()
            source = read_tables(path)[0][1]
            store = ChannelStore()
            ids = ingest(store, path)
            self.assertEqual(len(ids), 1)
            channel = store.channels[ids[0]]
            self.assertEqual((channel.coordinate_kind, channel.coordinate_unit), ('time', 'min'))
            self.assertEqual(channel.attributes['coordinate_column'], source.columns[0])
            self.assertEqual(channel.attributes['time_origin'], '2001-02-03T04:05:06.700000')
            np.testing.assert_allclose(channel.x * 60, seconds, rtol=0, atol=1e-10)
            np.testing.assert_array_equal(channel.y, [1, 2, 3, 4, 5, 6])
            pd.testing.assert_frame_equal(next(iter(store.datasets.values())).frame, source)
            self.assertEqual(source.iloc[:, 0].tolist(), stamps)
            parsed = extract_datetime_series(source, fallback=False)
            np.testing.assert_allclose((parsed - parsed.iloc[0]).dt.total_seconds(), seconds, rtol=0, atol=1e-10)
            self.assertEqual(path.read_bytes(), original)

    def test_bom_split_date_clock_preserves_subseconds_duplicates_and_source(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'split-clock.csv'
            frame = pd.DataFrame({
                ' Date ': ['="2026-11-10"', '="2026-11-10"', '="2026-11-11"', '="2026-11-11"'],
                ' Time ': ['="23:59:59.900"', '="23:59:59.900"', '="00:00:00.0005"', '="00:00:00.1005"'],
                'Signal': [1, 2, 3, 4],
            })
            frame.to_csv(path, index=False, encoding='utf-8-sig')
            original = path.read_bytes()
            source = read_tables(path)[0][1]
            store = ChannelStore()
            ids = ingest(store, path)
            self.assertEqual(len(ids), 1)
            channel = store.channels[ids[0]]
            self.assertEqual((channel.coordinate_kind, channel.coordinate_unit), ('time', 'min'))
            self.assertEqual(channel.attributes['coordinate_selection'], 'automatic')
            self.assertEqual(channel.attributes['coordinate_column'], source.columns[0])
            self.assertEqual(channel.attributes['time_origin'], '2026-11-10T23:59:59.900000')
            np.testing.assert_allclose(channel.x * 60, [0, 0, .1005, .2005], rtol=0, atol=1e-10)
            np.testing.assert_array_equal(channel.y, [1, 2, 3, 4])
            pd.testing.assert_frame_equal(next(iter(store.datasets.values())).frame, source)
            parsed = extract_datetime_series(source, fallback=False)
            np.testing.assert_allclose((parsed - parsed.iloc[0]).dt.total_seconds(), [0, 0, .1005, .2005], rtol=0, atol=1e-10)
            pd.testing.assert_frame_equal(source, read_tables(path)[0][1])
            self.assertEqual(path.read_bytes(), original)

    def test_numeric_calendar_date_uses_its_paired_clock_text(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'calendar-clock.csv'
            for encoding in ('utf-8', 'utf-8-sig'):
                with self.subTest(encoding=encoding):
                    frame = pd.DataFrame({'Date': [20261110, 20261110, 20261111],
                                          'Time': ['23:59:59.900', '23:59:59.999', '00:00:00.001'],
                                          'Signal': [10, 20, 30]})
                    frame.to_csv(path, index=False, encoding=encoding)
                    original = path.read_bytes()
                    source = read_tables(path)[0][1]
                    store = ChannelStore()
                    channel = store.channels[ingest(store, path)[0]]
                    self.assertEqual(channel.attributes['time_origin'], '2026-11-10T23:59:59.900000')
                    np.testing.assert_allclose(channel.x * 60, [0, .099, .101], rtol=0, atol=1e-10)
                    np.testing.assert_array_equal(channel.y, [10, 20, 30])
                    pd.testing.assert_frame_equal(next(iter(store.datasets.values())).frame, source)
                    self.assertEqual(path.read_bytes(), original)

    def test_compact_calendar_date_with_invalid_row_never_becomes_elapsed_seconds(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'partial-calendar.csv'
            for invalid in ('invalid date', None, 202611, 2026111):
                with self.subTest(invalid=invalid):
                    pd.DataFrame({'Date': [20261110, 20261110, invalid, 20261110, 20261110],
                                  'Time': ['12:00:00.000', '12:00:00.100', '12:00:00.200', '12:00:00.300', '12:00:00.400'],
                                  'Signal': [1, 2, 3, 4, 5]}).to_csv(path, index=False, encoding='utf-8-sig')
                    original = path.read_bytes()
                    source = read_tables(path)[0][1]
                    store = ChannelStore()
                    ids = ingest(store, path)
                    self.assertEqual(len(ids), 1)
                    channel = store.channels[ids[0]]
                    self.assertEqual(channel.attributes['time_origin'], '2026-11-10T12:00:00')
                    np.testing.assert_allclose(channel.x * 60, [0, .1, .3, .4], rtol=0, atol=1e-10)
                    np.testing.assert_array_equal(channel.y, [1, 2, 4, 5])
                    pd.testing.assert_frame_equal(next(iter(store.datasets.values())).frame, source)
                    self.assertEqual(len(source), 5)
                    self.assertEqual(path.read_bytes(), original)

    def test_ambiguous_compact_date_mix_is_rejected_instead_of_used_as_seconds(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'ambiguous-calendar.csv'
            for invalid in (202611, 2026111):
                with self.subTest(invalid=invalid):
                    pd.DataFrame({'Date': [20261110, 20261110, invalid],
                                  'Time': ['12:00:00.000', '12:00:00.100', '12:00:00.200'],
                                  'Signal': [1, 2, 3]}).to_csv(path, index=False)
                    original = path.read_bytes()
                    with self.assertRaisesRegex(ValueError, 'calendar Date'):
                        ingest(ChannelStore(), path)
                    self.assertEqual(path.read_bytes(), original)

    def test_sparse_explicit_numeric_clock_honors_millisecond_units(self):
        frame = pd.DataFrame({'Clock Readout': [''] * 256 + ['100'] * 20 + ['bad'],
                              'Signal': np.arange(277)})
        before = frame.copy(deep=True)
        store = ChannelStore()
        channel = store.channels[ingest_table(store, 'Sparse clock', frame, 'unavailable.csv',
                                             time_column='Clock Readout', coordinate_unit='ms')[0]]
        np.testing.assert_allclose(channel.x * 60, np.full(20, .1), rtol=0, atol=1e-10)
        np.testing.assert_array_equal(channel.y, np.arange(256, 276))
        self.assertEqual(channel.attributes['original_coordinate_unit'], 'ms')
        self.assertEqual(channel.attributes['coordinate_selection'], 'explicit')
        pd.testing.assert_frame_equal(next(iter(store.datasets.values())).frame, before)
        pd.testing.assert_frame_equal(frame, before)

    def test_paired_date_clock_keeps_explicit_clock_unit_and_sample_overrides(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'overrides.csv'
            pd.DataFrame({'Date': [20261110, 20261110, 20261110],
                          'Time': ['12:00:00.000', '12:00:00.100', '12:00:00.200'],
                          'Elapsed': [1000, 1002, 1003], 'Signal': [1, 2, 3]}).to_csv(path, index=False, encoding='utf-8-sig')
            for kwargs, expected, kind in (
                    ({'time_column': 'Elapsed', 'coordinate_unit': 'ms'}, np.array([1000, 1002, 1003]) / 60000, 'time'),
                    ({'coordinate_unit': 's'}, np.array([20261110, 20261110, 20261110]) / 60, 'time'),
                    ({'force_sample': True}, [0, 1, 2], 'sample')):
                with self.subTest(kwargs=kwargs):
                    store = ChannelStore()
                    ingest(store, path, **kwargs)
                    channel = next(c for c in store.channels.values() if c.name == 'Signal')
                    self.assertEqual(channel.coordinate_kind, kind)
                    np.testing.assert_allclose(channel.x, expected, rtol=0, atol=1e-12)
                    np.testing.assert_array_equal(channel.y, [1, 2, 3])

    def test_retained_table_projection_keeps_source_and_coordinate_choices(self):
        source = pd.DataFrame({'Clock Readout': [60., 60., 120.], 'Signal': [4., 5., 6.]}, index=[7, 3, 5])
        source.attrs['instrument'] = {'name': 'Synthetic logger'}
        before = source.copy(deep=True)
        choices = (
            ({}, 'automatic', None, 'sample', [0, 1, 2]),
            ({'time_column': 'Clock Readout', 'coordinate_unit': 's'}, 'explicit', 'Clock Readout', 'time', [1, 1, 2]),
            ({'force_sample': True}, 'sample', None, 'sample', [0, 1, 2]),
            ({'time_column': 'Clock Readout', 'coordinate_unit': 'sample'}, 'sample', 'Clock Readout', 'sample', [60, 60, 120]),
        )
        for kwargs, selection, column, kind, expected in choices:
            with self.subTest(kwargs=kwargs), patch('app_ingestion.read_tables', side_effect=AssertionError('Do not reread the source file')):
                store = ChannelStore()
                ingest_table(store, 'Retained sheet', source, 'unavailable.csv', **kwargs)
                channel = next(c for c in store.channels.values() if c.name == 'Signal')
                self.assertEqual(channel.attributes['coordinate_selection'], selection)
                self.assertEqual(channel.attributes['coordinate_column'], column)
                self.assertEqual(channel.coordinate_kind, kind)
                np.testing.assert_array_equal(channel.x, expected)
                np.testing.assert_array_equal(channel.y, [4, 5, 6])
                dataset = next(iter(store.datasets.values()))
                self.assertEqual((dataset.name, dataset.source), ('Retained sheet', 'unavailable.csv'))
                self.assertIsNot(dataset.frame, source)
                pd.testing.assert_frame_equal(dataset.frame, before)
                pd.testing.assert_frame_equal(source, before)
                self.assertEqual(dataset.frame.attrs, before.attrs)
                self.assertEqual(source.attrs, before.attrs)
        numeric_key = source.rename(columns={'Clock Readout': 0})
        store = ChannelStore()
        ids = ingest_table(store, 'Numeric heading', numeric_key, 'unavailable.xlsx', time_column=0, coordinate_unit='s')
        self.assertEqual(len(ids), 1)
        channel = store.channels[ids[0]]
        self.assertEqual(channel.attributes['coordinate_column'], 0)
        self.assertEqual(channel.attributes['coordinate_selection'], 'explicit')
        np.testing.assert_array_equal(channel.x, [1, 1, 2])
        pd.testing.assert_frame_equal(next(iter(store.datasets.values())).frame, numeric_key)

    def test_multiple_tables_keep_separate_frames_and_coordinate_provenance(self):
        tables = [
            ('Timed sheet', pd.DataFrame({'\ufeffdatetime': ['="2026-11-10 12:00:00.000"', '="2026-11-10 12:00:00.100"'],
                                         'Power [W]': [10, 20]})),
            ('Untimed sheet', pd.DataFrame({'Clock readout': [100, 200, 300], 'Speed [RPM]': [1, 2, 3]}, index=[4, 5, 7])),
        ]
        store = ChannelStore()
        with patch('app_ingestion.read_tables', return_value=tables) as reader:
            ingest(store, 'missing-workbook.xlsx')
        reader.assert_called_once_with('missing-workbook.xlsx')
        self.assertEqual(len(store.datasets), 2)
        for dataset, (name, frame) in zip(store.datasets.values(), tables):
            self.assertEqual((dataset.name, dataset.source), (name, 'missing-workbook.xlsx'))
            pd.testing.assert_frame_equal(dataset.frame, frame)
            channels = [c for c in store.channels.values() if c.dataset_id == dataset.id]
            for channel in channels:
                self.assertEqual(channel.attributes['coordinate_selection'], 'automatic')
                if name == 'Timed sheet':
                    self.assertEqual(channel.attributes['coordinate_column'], '\ufeffdatetime')
                    np.testing.assert_allclose(channel.x * 60, [0, .1], rtol=0, atol=1e-10)
                else:
                    self.assertEqual(channel.coordinate_kind, 'sample')
                    self.assertIsNone(channel.attributes['coordinate_column'])
                    np.testing.assert_array_equal(channel.x, [0, 1, 2])

    def test_utf8_bom_before_datetime_heading_with_excel_timestamp_literals(self):
        text=['="2001-02-03 04:00:00.001"','="2001-02-03 04:00:00.099"','="2001-02-03 04:02:00.501"']
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'bom-clock.csv'
            pd.DataFrame({'datetime':text,'Speed [RPM]':[0,10,20]}).to_csv(path,index=False,encoding='utf-8-sig')
            original=path.read_bytes()
            store=ChannelStore();ids=ingest(store,path)
            self.assertEqual(len(ids),1)
            channel=store.channels[ids[0]]
            self.assertEqual(channel.coordinate_kind,'time')
            self.assertEqual(channel.attributes['time_origin'],'2001-02-03T04:00:00.001000')
            np.testing.assert_allclose(channel.x,[0,.098/60,120.5/60],atol=1e-12)
            self.assertEqual(next(iter(store.datasets.values())).frame.iloc[:,0].tolist(),text)
            self.assertEqual(path.read_bytes(),original)

    def test_whitespace_in_clock_heading_preserves_millisecond_units(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'elapsed.csv'
            pd.DataFrame({' time [ms] ':[60000,60002,120000],'Signal':[1,2,3]}).to_csv(path,index=False)
            store=ChannelStore();ids=ingest(store,path)
            self.assertEqual(len(ids),1)
            channel=store.channels[ids[0]]
            self.assertEqual(channel.coordinate_kind,'time')
            np.testing.assert_allclose(channel.x,[1,60002/60000,2],atol=1e-12)

    def test_no_clock_keeps_samples_and_explicit_sample_import_overrides_timestamps(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'untimed.csv'
            pd.DataFrame({'Row ID':[100,200,300],'Remaining time [min]':[3,2,1],'Signal':[1,2,3]}).to_csv(path,index=False)
            store=ChannelStore();ingest(store,path)
            for channel in store.channels.values():
                self.assertEqual(channel.coordinate_kind,'sample')
                np.testing.assert_array_equal(channel.x,[0,1,2])
            pd.DataFrame({'datetime':['="2026-10-30 12:00:00.001"','="2026-10-30 12:00:01.002"'],'Signal':[1,2]}).to_csv(path,index=False)
            store=ChannelStore();ingest(store,path,force_sample=True)
            channel=next(c for c in store.channels.values() if c.name=='Signal')
            self.assertEqual(channel.coordinate_kind,'sample')
            np.testing.assert_array_equal(channel.x,[0,1])

    def test_wrapped_millisecond_timestamps_through_both_import_paths(self):
        text = ['="2001-02-03 05:00:00.123"',
                '="2001-02-03 05:00:00.125"',
                '="2001-02-03 05:03:00.5798"']
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'instrument.csv'
            pd.DataFrame({'timestamp': text, 'Power [W]': [1., 2., 3.]}).to_csv(path, index=False)
            frame = smart_read_file(path)
            before = frame.copy(deep=True)
            parsed = extract_datetime_series(frame, fallback=False)
            expected = pd.to_datetime([value[2:-1] for value in text])
            np.testing.assert_array_equal(parsed.to_numpy(), expected.to_numpy())
            pd.testing.assert_frame_equal(frame, before)
            store = ChannelStore()
            ids = ingest(store, path)
            self.assertEqual(len(ids), 1)
            channel = store.channels[ids[0]]
            self.assertEqual(channel.coordinate_kind, 'time')
            self.assertEqual(channel.coordinate_unit, 'min')
            self.assertEqual(channel.attributes['time_origin'], expected[0].isoformat())
            np.testing.assert_allclose(channel.x, [0, .002/60, 180.4568/60], atol=1e-10)
            self.assertEqual(next(iter(store.datasets.values())).frame['timestamp'].tolist(), text)

    def test_wrapped_separate_date_and_clock_with_invalid_row(self):
        frame = pd.DataFrame({'date': ['="2026-10-30"']*3,
                              'time': ['="23:59:59.999"', 'invalid', '="12:00:00.001"']})
        parsed = extract_datetime_series(frame, fallback=False)
        self.assertEqual(parsed.iloc[0], pd.Timestamp('2026-10-30 23:59:59.999'))
        self.assertTrue(pd.isna(parsed.iloc[1]))
        self.assertEqual(parsed.iloc[2], pd.Timestamp('2026-10-30 12:00:00.001'))

    def test_only_complete_text_literals_are_unwrapped(self):
        source = pd.Series([' ="text" ', '=1+1', '=HYPERLINK("example")', None,
                            '2026-10-30', '="broken', '="a"&"b"'])
        parsed = timestamp_text(source)
        self.assertEqual(parsed.iloc[0], 'text')
        for index in (1, 2, 4, 5, 6):
            self.assertEqual(parsed.iloc[index], source.iloc[index])
        self.assertTrue(pd.isna(parsed.iloc[3]))

    def test_direct_import_uses_clock_rollover_parser(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'clock.csv'
            pd.DataFrame({'time': ['="23:59:59.999"', '="00:00:00.001"'],
                          'voltage': [1, 2]}).to_csv(path,index=False)
            store = ChannelStore()
            channel = store.channels[ingest(store,path)[0]]
            np.testing.assert_allclose(channel.x,[0,.002/60],atol=1e-12)


if __name__ == '__main__':
    unittest.main()
