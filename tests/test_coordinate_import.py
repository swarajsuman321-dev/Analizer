"""Ordinary Open reviews unknown clocks without partially changing a workspace."""
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import zipfile

import numpy as np
import pandas as pd
from PySide6 import QtCore, QtWidgets

from app_channel_store import Channel, ChannelStore, Dataset
from app_coordinate_import import (CoordinateChoice, CoordinateImportDialog,
                                   automatic_sample_datasets, reproject_import)
from app_ingestion import ingest_table
from app_release_acceptance import acceptance_worker_events
from app_workbench import AdvancedStudioWindow


class CoordinateImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        environment = patch.dict(os.environ, {'ANALIZER_SETTINGS_DIR': str(self.root / 'settings'),
                                               'ANALIZER_OUTPUT_DIR': str(self.root / 'output')})
        environment.start()
        self.addCleanup(environment.stop)
        self.errors = []
        warnings = patch.object(QtWidgets.QMessageBox, 'warning',
                                side_effect=lambda parent, title, text, *args: self.errors.append((title, text)))
        warnings.start()
        self.addCleanup(warnings.stop)
        self.window = None

    def tearDown(self):
        if self.window is not None:
            if self.window.busy or self.window.workers:
                self.window.cancel_operation()
                self.wait_workers()
            self.window.close()
        self.app.processEvents()
        # The manual event loop does not dispatch deleteLater by itself for
        # standalone dialogs. Finish their destruction within the owning test.
        QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        self.app.processEvents()
        self.assertFalse(any(isinstance(widget, CoordinateImportDialog)
                             for widget in self.app.topLevelWidgets()))
        self.assertEqual(self.errors, [])

    def make_window(self):
        self.window = AdvancedStudioWindow()
        self.window.show()
        self.app.processEvents()
        return self.window

    def wait_workers(self):
        deadline = time.monotonic() + 10
        while (self.window.busy or self.window.workers) and time.monotonic() < deadline:
            acceptance_worker_events(self.app)
        self.assertFalse(self.window.busy, 'The background import did not finish')
        self.assertFalse(self.window.workers)

    def open_files(self, paths, choose):
        with patch.object(QtWidgets.QFileDialog, 'getOpenFileNames', return_value=([str(p) for p in paths], '')), \
                patch.object(CoordinateImportDialog, 'exec', choose):
            self.assertTrue(self.window.open_data())
            self.wait_workers()

    def select(self, dialog, column=None, unit=None, *, samples=False):
        index = len(dialog.columns) + 1 if samples else dialog.columns.index(column) + 1
        dialog.coordinate.setCurrentIndex(index)
        if unit is not None:
            dialog.unit.setCurrentIndex(dialog.unit.findData(unit))
        self.assertTrue(dialog.continue_button.isEnabled())
        return QtWidgets.QDialog.DialogCode.Accepted

    def write_csv(self, name, contents):
        path = self.root / name
        path.write_text(contents, encoding='utf-8')
        return path

    def test_numeric_choice_requires_unit_and_preserves_original_column_keys(self):
        source = pd.DataFrame({0: [0, 100, 200], '0': [4, 5, 6]})
        dialog = CoordinateImportDialog(Dataset('Table', source, 'recording.csv'))
        try:
            self.assertFalse(dialog.continue_button.isEnabled())
            dialog.coordinate.setCurrentIndex(1)
            self.assertTrue(dialog.unit.isEnabled())
            self.assertEqual(dialog.unit.currentIndex(), 0)
            self.assertFalse(dialog.continue_button.isEnabled())
            with self.assertRaisesRegex(ValueError, 'recorded time unit'):
                dialog.choice()
            dialog.unit.setCurrentIndex(dialog.unit.findData('ms'))
            self.assertEqual(dialog.choice(), CoordinateChoice(0, 'ms'))
            dialog.coordinate.setCurrentIndex(2)
            self.assertFalse(dialog.continue_button.isEnabled())
            dialog.unit.setCurrentIndex(dialog.unit.findData('s'))
            self.assertEqual(dialog.choice(), CoordinateChoice('0', 's'))
        finally:
            dialog.deleteLater()

    def test_timestamp_text_and_declared_units_do_not_require_a_guess(self):
        cases = [
            (pd.DataFrame({'Captured': ['2026-12-03 10:00:00.000', '2026-12-03 10:00:00.100'],
                           'Power': [1, 2]}), None),
            (pd.DataFrame({'Captured (ms)': [0, 100], 'Power': [1, 2]}), 'ms'),
            (pd.DataFrame({'Captured': ['ms', '0', '100'], 'Power': ['W', '1', '2']}), 'ms'),
        ]
        for source, expected in cases:
            with self.subTest(expected_unit=expected, columns=list(source.columns)):
                before = source.copy(deep=True)
                dialog = CoordinateImportDialog(Dataset('Table', source, 'recording.csv'))
                try:
                    dialog.coordinate.setCurrentIndex(1)
                    self.assertTrue(dialog.continue_button.isEnabled())
                    self.assertEqual(dialog.choice().unit, expected)
                    self.assertTrue(dialog.unit.isEnabled())
                    pd.testing.assert_frame_equal(source, before)
                finally:
                    dialog.deleteLater()

    def test_only_new_automatic_sample_fallbacks_need_review(self):
        store = ChannelStore()
        frame = pd.DataFrame({'Captured': [0, 100, 200], 'Power': [1, 2, 3]})
        automatic = ingest_table(store, 'Unknown', frame, 'unknown.csv')
        ingest_table(store, 'Explicit samples', frame, 'samples.csv', force_sample=True)
        ingest_table(store, 'Sample unit', frame, 'unit.csv', coordinate_unit='sample')
        ingest_table(store, 'Recognized', frame.rename(columns={'Captured': 'Time (ms)'}), 'timed.csv')
        legacy = Dataset('Legacy workspace', frame, 'legacy.csv')
        store.datasets[legacy.id] = legacy
        store.add(Channel('Legacy', np.arange(3.), np.arange(3.), coordinate_kind='sample',
                          coordinate_unit='sample', dataset_id=legacy.id))
        tdms = Dataset('TDMS', frame, 'native.tdms')
        store.datasets[tdms.id] = tdms
        store.add(Channel('Native', np.arange(3.), np.arange(3.), coordinate_kind='sample',
                          coordinate_unit='sample', dataset_id=tdms.id,
                          attributes={'coordinate_selection': 'automatic', 'format': 'TDMS'}))
        self.assertEqual([d.id for d in automatic_sample_datasets(store)],
                         [store.channels[automatic[0]].dataset_id])

    def test_fresh_open_projects_the_chosen_clock_in_a_real_worker_and_merges_once(self):
        window = self.make_window()
        path = self.write_csv('new.csv', 'Captured,Power (W)\n0,10\n100,20\n200.5,30\n')
        before = path.read_bytes()
        threads = []
        def project(*args, **kwargs):
            threads.append(threading.get_ident())
            return ingest_table(*args, **kwargs)
        with patch('app_coordinate_import.ingest_table', side_effect=project), \
                patch.object(window, 'merge_store', wraps=window.merge_store) as merge:
            self.open_files([path], lambda dialog: self.select(dialog, 'Captured', 'ms'))
            self.assertEqual(merge.call_count, 1)
        self.assertEqual(len(threads), 1)
        self.assertNotEqual(threads[0], threading.get_ident())
        self.assertEqual(len(window.store.datasets), 1)
        self.assertEqual(len(window.store.channels), 1)
        channel = next(iter(window.store.channels.values()))
        np.testing.assert_allclose(channel.x, np.array([0, 100, 200.5]) / 60000)
        np.testing.assert_array_equal(channel.y, [10, 20, 30])
        self.assertEqual((channel.coordinate_kind, channel.coordinate_unit), ('time', 'min'))
        self.assertEqual(channel.attributes['coordinate_selection'], 'explicit')
        self.assertEqual(channel.attributes['coordinate_column'], 'Captured')
        self.assertEqual(path.read_bytes(), before)
        pd.testing.assert_frame_equal(next(iter(window.store.datasets.values())).frame, pd.read_csv(path))

    def test_keep_sample_numbers_is_an_explicit_choice_without_a_rate(self):
        window = self.make_window()
        path = self.write_csv('samples.csv', 'Counter,Power (W)\n100,10\n200,20\n300,30\n')
        self.open_files([path], lambda dialog: self.select(dialog, samples=True))
        self.assertEqual(len(window.store.datasets), 1)
        self.assertEqual(len(window.store.channels), 2)
        for channel in window.store.channels.values():
            np.testing.assert_array_equal(channel.x, [0, 1, 2])
            self.assertEqual((channel.coordinate_kind, channel.coordinate_unit), ('sample', 'sample'))
            self.assertEqual(channel.attributes['coordinate_selection'], 'sample')

    def test_cancel_after_an_earlier_choice_preserves_the_entire_mixed_batch(self):
        window = self.make_window()
        existing = ChannelStore()
        ingest_table(existing, 'Already open', pd.DataFrame({'Time (s)': [0, 1], 'Power (W)': [5, 6]}), 'prior.csv')
        window.merge_store(existing)
        before_ids = set(window.store.channels)
        before_datasets = set(window.store.datasets)
        before_views = deepcopy([workspace.state() for workspace in window.workspaces])
        timed = self.write_csv('recognized.csv', 'Time (s),Power (W)\n0,1\n1,2\n')
        first = self.write_csv('first.csv', 'Captured,Power (W)\n0,1\n100,2\n')
        second = self.write_csv('second.csv', 'Tick,Power (W)\n0,3\n200,4\n')
        reviewed = []
        def choose(dialog):
            reviewed.append(dialog.dataset.name)
            if len(reviewed) == 1:
                return self.select(dialog, 'Captured', 'ms')
            return QtWidgets.QDialog.DialogCode.Rejected
        with patch.object(window, 'merge_store', wraps=window.merge_store) as merge:
            self.open_files([timed, first, second], choose)
            merge.assert_not_called()
        self.assertEqual(reviewed, ['first.csv', 'second.csv'])
        self.assertEqual(set(window.store.channels), before_ids)
        self.assertEqual(set(window.store.datasets), before_datasets)
        self.assertEqual([workspace.state() for workspace in window.workspaces], before_views)
        self.assertIn('workspace unchanged', window.statusBar().currentMessage())

    def test_multiple_source_tables_are_reviewed_separately_without_rereading(self):
        window = self.make_window()
        path = self.root / 'tables.zip'
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('milliseconds.csv', 'Tick,Power (W)\n0,1\n100,2\n200,3\n')
            archive.writestr('seconds.csv', 'Acquired,Power (W)\n0,4\n2,5\n4,6\n')
        from app_ingestion import read_tables
        reviewed = []
        def choose(dialog):
            reviewed.append(dialog.dataset.name)
            # The source may disappear while this modal review is open. All
            # table decisions must use the data already read by the import.
            path.unlink(missing_ok=True)
            if dialog.dataset.name == 'milliseconds.csv':
                return self.select(dialog, 'Tick', 'ms')
            return self.select(dialog, 'Acquired', 's')
        with patch('app_ingestion.read_tables', wraps=read_tables) as read, \
                patch.object(window, 'merge_store', wraps=window.merge_store) as merge:
            self.open_files([path], choose)
            self.assertEqual(read.call_count, 1)
            self.assertEqual(merge.call_count, 1)
        self.assertEqual(reviewed, ['milliseconds.csv', 'seconds.csv'])
        self.assertEqual(len(window.store.datasets), 2)
        self.assertEqual(len(window.store.channels), 2)
        for channel in window.store.channels.values():
            dataset = window.store.datasets[channel.dataset_id]
            self.assertEqual(dataset.source, str(path))
            raw = dataset.frame.iloc[:, 0].to_numpy(dtype=float)
            factor = 60000 if dataset.name == 'milliseconds.csv' else 60
            np.testing.assert_allclose(channel.x, raw / factor)
            np.testing.assert_array_equal(channel.y, dataset.frame['Power (W)'])

    def test_normal_timed_open_bypasses_review_and_manual_finish_remains_compatible(self):
        window = self.make_window()
        path = self.write_csv('known.csv', 'Time (ms),Power (W)\n0,1\n100,2\n')
        def unexpected(dialog):
            raise AssertionError('A recognized clock must not ask for a coordinate')
        self.open_files([path], unexpected)
        channel = next(iter(window.store.channels.values()))
        np.testing.assert_allclose(channel.x, [0, 100 / 60000])
        manual = ChannelStore()
        ingest_table(manual, 'Manual', pd.DataFrame({'Value': [1, 2]}), 'manual.csv', force_sample=True)
        with patch.object(CoordinateImportDialog, 'exec', unexpected):
            window.finish_import(manual)
        self.assertTrue(set(manual.channels).issubset(window.store.channels))

    def test_text_choice_preserves_timestamp_text_and_subsecond_intervals(self):
        window = self.make_window()
        path = self.write_csv('text.csv',
                              'Captured,Power (W)\n2026-12-03 10:00:00.000,1\n2026-12-03 10:00:00.100,2\n'
                              '2026-12-03 10:00:00.200500,3\n')
        self.open_files([path], lambda dialog: self.select(dialog, 'Captured'))
        channel = next(iter(window.store.channels.values()))
        np.testing.assert_allclose(channel.x, np.array([0, .1, .2005]) / 60)
        self.assertEqual(len(window.store.channels), 1)
        pd.testing.assert_frame_equal(next(iter(window.store.datasets.values())).frame, pd.read_csv(path))

    def test_full_numeric_column_cannot_fall_back_to_seconds_from_a_text_preview(self):
        # The preview sees text while the complete parser reaches its numeric
        # threshold. No table may be merged using a unit the user did not choose.
        frame = pd.DataFrame({'Captured': ['not a timestamp'] * 256 + list(range(2048)),
                              'Power': np.arange(2304)})
        store = ChannelStore()
        ingest_table(store, 'Mixed values', frame, 'mixed.csv')
        dataset = next(iter(store.datasets.values()))
        before_ids = set(store.channels)
        with self.assertRaisesRegex(ValueError, 'recorded numeric time unit'):
            reproject_import(store, {dataset.id: CoordinateChoice('Captured')})
        self.assertEqual(set(store.channels), before_ids)
        self.assertTrue(all(c.coordinate_kind == 'sample' for c in store.channels.values()))
        pd.testing.assert_frame_equal(dataset.frame, frame)

    def test_sparse_numeric_clock_requires_units_even_after_an_empty_preview(self):
        frame = pd.DataFrame({'Captured': [''] * 256 + [str(100 * i) for i in range(1, 21)] + ['bad'],
                              'Power (W)': np.arange(277)})
        store = ChannelStore()
        ingest_table(store, 'Sparse clock', frame, 'sparse.csv')
        dataset = next(iter(store.datasets.values()))
        with self.assertRaisesRegex(ValueError, 'recorded numeric time unit'):
            reproject_import(store, {dataset.id: CoordinateChoice('Captured')})
        dialog = CoordinateImportDialog(dataset)
        try:
            dialog.coordinate.setCurrentIndex(1)
            self.assertFalse(dialog.numeric)
            self.assertTrue(dialog.unit.isEnabled())
            self.select(dialog, 'Captured', 'ms')
            result = reproject_import(store, {dataset.id: dialog.choice()})
        finally:
            dialog.deleteLater()
        self.assertEqual(len(result.channels), 1)
        channel = next(iter(result.channels.values()))
        np.testing.assert_allclose(channel.x, np.arange(1, 21) * 100 / 60000)
        np.testing.assert_array_equal(channel.y, np.arange(256, 276))
        pd.testing.assert_frame_equal(next(iter(result.datasets.values())).frame, frame)

    def test_worker_cancellation_keeps_existing_workspace_and_discards_staged_results(self):
        window = self.make_window()
        path = self.write_csv('cancel.csv', 'Captured,Power (W)\n0,1\n100,2\n')
        started = threading.Event()
        release = threading.Event()
        def project(*args, **kwargs):
            started.set()
            if not release.wait(5):
                raise TimeoutError('The test did not release the projection worker')
            return ingest_table(*args, **kwargs)
        try:
            with patch.object(QtWidgets.QFileDialog, 'getOpenFileNames', return_value=([str(path)], '')), \
                    patch.object(CoordinateImportDialog, 'exec', lambda dialog: self.select(dialog, 'Captured', 'ms')), \
                    patch('app_coordinate_import.ingest_table', side_effect=project), \
                    patch.object(window, 'merge_store', wraps=window.merge_store) as merge:
                window.open_data()
                deadline = time.monotonic() + 5
                while not started.is_set() and time.monotonic() < deadline:
                    acceptance_worker_events(self.app)
                self.assertTrue(started.is_set())
                self.assertTrue(window.busy)
                self.assertEqual(window.store.channels, {})
                window.cancel_operation()
                release.set()
                self.wait_workers()
                merge.assert_not_called()
        finally:
            release.set()
        self.assertEqual(window.store.channels, {})
        self.assertEqual(window.store.datasets, {})


if __name__ == '__main__':
    unittest.main()
