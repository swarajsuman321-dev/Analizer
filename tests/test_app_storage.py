"""Selected application data stays local without changing execution policy or OS TEMP."""
from contextlib import ExitStack
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

import app_storage as storage


class AppStorageTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        # Match the production resolver, including Windows short-name aliases
        # such as RUNNER~1 used by hosted runners' temporary-directory setting.
        self.base = Path(self.stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.application = self.base / 'approved application'
        self.application.mkdir()
        (self.application / '_internal').mkdir()
        (self.application / 'ApplianceSignalStudio.exe').write_bytes(b'not a real executable')
        self.profile = self.base / 'profile'
        self.os_temp = self.base / 'os-temp'
        self.os_temp.mkdir()
        self.stack.enter_context(patch.multiple(storage, _root=None, _managed=False,
                                               _initialized=False, _requested=False))
        self.stack.enter_context(patch.object(storage, 'application_directory', return_value=self.application))
        self.stack.enter_context(patch.object(tempfile, 'tempdir', str(self.os_temp)))
        self.stack.enter_context(patch.object(sys, 'frozen', False, create=True))
        self.stack.enter_context(patch.object(sys, 'argv', ['ApplianceSignalStudio.exe']))
        self.stack.enter_context(patch.dict(os.environ))
        for name in ('ANALIZER_MANAGED', 'ANALIZER_DATA_DIR', 'ANALIZER_SETTINGS_DIR',
                     'ANALIZER_OUTPUT_DIR', 'MPLCONFIGDIR'):
            os.environ.pop(name, None)
        os.environ.update(APPDATA=str(self.profile / 'Roaming'),
                          LOCALAPPDATA=str(self.profile / 'Local'),
                          TEMP=str(self.os_temp), TMP=str(self.os_temp), TMPDIR=str(self.os_temp))
        self.stack.enter_context(patch.object(Path, 'home', return_value=self.profile))

    def marker(self, value=None):
        path = self.application / storage.MANAGED_MARKER
        path.write_text(json.dumps(storage.MANAGED_IDENTITY if value is None else value), encoding='utf-8')
        return path

    def assert_no_profile_files(self):
        self.assertFalse(self.profile.exists())

    def emit_startup_error(self, text):
        import windows_entry
        stream = io.StringIO()
        # Avoid a native modal error box when these same tests run on Windows CI.
        with patch.object(sys, 'platform', 'linux'), patch.object(sys, 'stderr', stream):
            windows_entry.startup_error(text)
        return stream.getvalue()

    def test_managed_default_keeps_runtime_and_temporary_data_separate(self):
        self.marker()
        with patch.object(sys, 'frozen', True), \
             patch.object(sys, 'executable', str(self.application / 'ApplianceSignalStudio.exe')), \
             patch.object(sys, '_MEIPASS', str(self.application / '_internal'), create=True):
            self.assertTrue(storage.configure_storage(interactive=False))
            root = self.application / 'AnalyzerData'
            self.assertEqual(storage.data_directory(), root)
            self.assertTrue(storage.managed_mode())
            self.assertEqual(Path(tempfile.gettempdir()), root / 'Temp')
            with tempfile.TemporaryDirectory(prefix='analysis-') as scratch:
                self.assertEqual(Path(scratch).parent, root / 'Temp')
                (Path(scratch) / 'measurement.csv').write_text('time,value\n0,1\n', encoding='utf-8')
            self.assertFalse(Path(scratch).exists())
            evidence = storage.storage_diagnostics()
            self.assertEqual(evidence['runtime_dir'], str(self.application / '_internal'))
            self.assertEqual(evidence['temp_dir'], str(root / 'Temp'))
            self.assertFalse(evidence['plugins_enabled'])
            self.assertFalse(evidence['self_updates_enabled'])
        self.assert_no_profile_files()

    def test_custom_unicode_folder_routes_data_without_changing_os_or_loader_environment(self):
        root = self.base / 'Chosen data 数据 with spaces'
        protected = ('TMP', 'TEMP', 'TMPDIR', 'PATH', 'PYTHONPATH', '_MEIPASS2',
                     '_PYI_APPLICATION_HOME_DIR', 'PYINSTALLER_RESET_ENVIRONMENT')
        before = {key: os.environ.get(key) for key in protected}
        self.assertTrue(storage.configure_storage(root, managed=True, interactive=False))
        self.assertEqual({key: os.environ.get(key) for key in protected}, before)
        self.assertEqual(os.environ['MPLCONFIGDIR'], str(root / 'cache' / 'matplotlib'))
        self.assertEqual(Path(tempfile.gettempdir()), root / 'Temp')
        from app_lifecycle import settings_directory
        from app_output import output_directory, output_path
        self.assertEqual(settings_directory(), root / 'settings')
        self.assertEqual(output_directory(), root / 'output')
        self.assertEqual(output_path('result.csv'), root / 'output' / 'reports' / 'result.csv')
        self.assertEqual(output_path('mapping.json', 'templates'), root / 'settings' / 'templates' / 'mapping.json')
        self.assert_no_profile_files()

    def test_explicit_location_wins_over_legacy_profile_overrides(self):
        os.environ['ANALIZER_SETTINGS_DIR'] = str(self.profile / 'old-settings')
        os.environ['ANALIZER_OUTPUT_DIR'] = str(self.profile / 'old-output')
        root = self.base / 'chosen'
        storage.configure_storage(root, managed=True, interactive=False)
        from app_lifecycle import settings_directory
        from app_output import output_directory
        self.assertEqual(settings_directory(), root / 'settings')
        self.assertEqual(output_directory(), root / 'output')
        self.assert_no_profile_files()

    def test_unavailable_selected_root_never_recreates_it_or_falls_back(self):
        root = self.base / 'detachable-data'
        storage.configure_storage(root, managed=True, interactive=False)
        removed = self.base / 'removed-drive'
        root.rename(removed)
        from app_lifecycle import settings_directory
        from app_output import output_directory
        for operation in (settings_directory, output_directory):
            with self.assertRaisesRegex(OSError, 'unavailable'):
                operation()
        with self.assertRaises(OSError):
            tempfile.TemporaryFile()
        message = self.emit_startup_error('selected drive is unavailable')
        self.assertIn('No fallback log was written', message)
        self.assertFalse(root.exists())
        self.assert_no_profile_files()

    def test_denied_folder_can_only_use_an_explicit_new_choice(self):
        original = self.application / 'AnalyzerData'
        selected = self.base / 'IT-selected-data'
        validator = storage._validate_root

        def validate(path):
            if Path(path) == original:
                raise PermissionError('Office ACL denies writes')
            return validator(path)

        with patch.object(storage, '_validate_root', side_effect=validate), \
             patch.object(storage, '_choose_directory', return_value=selected) as chooser:
            self.assertTrue(storage.configure_storage(managed=True))
        chooser.assert_called_once_with(original, 'Office ACL denies writes')
        self.assertEqual(storage.data_directory(), selected)
        self.assertFalse(original.exists())
        self.assert_no_profile_files()

    def test_cancel_on_denied_location_exits_without_profile_fallback(self):
        with patch.object(storage, '_validate_root', side_effect=PermissionError('No writes allowed')), \
             patch.object(storage, '_choose_directory', return_value=None):
            self.assertFalse(storage.configure_storage(managed=True))
        self.assertIsNone(storage.data_directory())
        self.assertFalse(storage.storage_initialized())
        self.assertEqual(Path(tempfile.gettempdir()), self.os_temp)
        self.assertNotIn('MPLCONFIGDIR', os.environ)
        self.assertFalse((self.application / 'AnalyzerData').exists())
        self.assert_no_profile_files()

    def test_explicit_chooser_cancel_creates_no_data(self):
        with patch.object(storage, '_choose_directory', return_value=None) as chooser:
            self.assertFalse(storage.configure_storage(managed=True, choose=True))
        chooser.assert_called_once()
        self.assertIsNone(storage.data_directory())
        self.assertEqual(list((self.application / '_internal').iterdir()), [])
        self.assertFalse((self.application / 'AnalyzerData').exists())
        self.assert_no_profile_files()

    def test_unattended_failure_surfaces_without_chooser_or_profile_log(self):
        with patch.object(storage, '_validate_root', side_effect=PermissionError('Folder denied')), \
             patch.object(storage, '_choose_directory') as chooser:
            with self.assertRaisesRegex(PermissionError, 'Folder denied'):
                storage.configure_storage(self.base / 'requested', interactive=False)
        chooser.assert_not_called()
        self.assertIn('No fallback log was written', self.emit_startup_error('Folder denied'))
        self.assert_no_profile_files()

    def test_invalid_marker_remains_managed_and_does_not_write_profile(self):
        path = self.marker({'schema': 99, 'mode': 'managed'})
        with self.assertRaisesRegex(ValueError, 'Invalid managed-deployment'):
            storage.configure_storage(interactive=False)
        self.assertTrue(storage.managed_mode())
        self.assertIsNone(storage.data_directory())
        self.assertIn('No fallback log was written', self.emit_startup_error('Invalid marker'))
        # Explicit --managed must not short-circuit validation of a bad marker.
        with self.assertRaisesRegex(ValueError, 'Invalid managed-deployment'):
            storage.configure_storage(managed=True, interactive=False)
        path.write_text('{broken json', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Cannot read managed-deployment'):
            storage.configure_storage(managed=True, interactive=False)
        self.assert_no_profile_files()

    def test_invalid_runtime_layout_stops_before_creating_data(self):
        self.marker()
        with patch.object(sys, 'frozen', True), \
             patch.object(sys, '_MEIPASS', str(self.os_temp / '_MEI123'), create=True):
            with self.assertRaisesRegex(ValueError, 'complete folder package'):
                storage.configure_storage(interactive=False)
        self.assertFalse((self.application / 'AnalyzerData').exists())
        self.assertEqual(Path(tempfile.gettempdir()), self.os_temp)
        self.assert_no_profile_files()

    def test_data_root_rejects_program_root_parent_and_dependencies(self):
        for candidate in (self.application, self.base, self.application / '_internal',
                          self.application / '_internal' / 'data', Path('relative-data')):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                storage.configure_storage(candidate, managed=True, interactive=False)
        self.assertEqual(list((self.application / '_internal').iterdir()), [])
        self.assertIsNone(storage.data_directory())
        self.assert_no_profile_files()

    def test_preexisting_symlink_subfolder_cannot_escape_selection(self):
        root = self.base / 'data'
        root.mkdir()
        outside = self.base / 'outside'
        outside.mkdir()
        try:
            (root / 'cache').symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest('Host does not allow creating directory symlinks: ' + str(exc))
        with self.assertRaisesRegex(ValueError, 'outside the chosen location'):
            storage.configure_storage(root, managed=True, interactive=False)
        self.assertEqual(list(outside.iterdir()), [])
        self.assertIsNone(storage.data_directory())
        self.assert_no_profile_files()

    def test_later_subfolder_redirection_is_rejected(self):
        root = self.base / 'data'
        storage.configure_storage(root, managed=True, interactive=False)
        outside = self.base / 'outside'
        outside.mkdir()
        (root / 'logs').rmdir()
        try:
            (root / 'logs').symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest('Host does not allow creating directory symlinks: ' + str(exc))
        with self.assertRaisesRegex(OSError, 'outside the chosen location'):
            storage.data_subdirectory('logs')
        self.assertIn('No fallback log was written', self.emit_startup_error('logs redirected'))
        self.assertEqual(list(outside.iterdir()), [])
        self.assert_no_profile_files()

    def test_managed_storage_does_not_discover_migrate_or_register_other_installations(self):
        root = self.base / 'data'
        storage.configure_storage(root, managed=True, interactive=False)
        import app_lifecycle
        with patch.object(app_lifecycle, 'installation_roots') as roots, \
             patch.object(app_lifecycle, 'registry_installations') as registry, \
             patch.object(app_lifecycle, 'migrate_user_files') as migrate:
            self.assertEqual(app_lifecycle.prepare_user_data(), [])
            app_lifecycle.finalize_installation()
        roots.assert_not_called()
        registry.assert_not_called()
        migrate.assert_not_called()
        self.assertEqual(list((root / 'settings').iterdir()), [])
        self.assert_no_profile_files()

    def test_startup_log_is_written_only_in_selected_data_folder(self):
        root = self.base / 'data'
        storage.configure_storage(root, managed=True, interactive=False)
        message = self.emit_startup_error('synthetic startup details')
        self.assertEqual((root / 'logs' / 'startup-error.log').read_text(encoding='utf-8'),
                         'synthetic startup details')
        self.assertIn(str(root / 'logs' / 'startup-error.log'), message)
        self.assert_no_profile_files()

    def test_managed_updates_category_cannot_create_executable_staging(self):
        root = self.base / 'data'
        storage.configure_storage(root, managed=True, interactive=False)
        with self.assertRaisesRegex(PermissionError, 'IT administrator'):
            storage.data_subdirectory('updates')
        self.assertFalse((root / 'updates').exists())

    def test_ordinary_launch_retains_legacy_storage_and_process_temp(self):
        os.environ['MPLCONFIGDIR'] = str(self.base / 'prior-cache')
        self.assertTrue(storage.configure_storage(interactive=False))
        self.assertFalse(storage.managed_mode())
        self.assertIsNone(storage.data_directory())
        self.assertEqual(Path(tempfile.gettempdir()), self.os_temp)
        self.assertEqual(os.environ['MPLCONFIGDIR'], str(self.base / 'prior-cache'))
        from app_lifecycle import settings_directory
        self.assertEqual(settings_directory(), self.profile / 'Roaming' / 'ApplianceSignalStudio')
        self.assertFalse((self.application / 'AnalyzerData').exists())

    def test_bootstrap_cancellation_does_not_start_the_application(self):
        import windows_entry
        with patch.object(sys, 'argv', ['App.exe', '--managed', '--choose-data-dir']), \
             patch.object(storage, '_choose_directory', return_value=None), \
             patch('app_installation.hold_application_mutex') as mutex, \
             patch('main.run') as run:
            self.assertEqual(windows_entry.entry_main(), 0)
        run.assert_not_called()
        mutex.assert_not_called()
        self.assert_no_profile_files()

    def test_runtime_cache_hook_defers_for_marker_or_data_selection(self):
        hook = Path(__file__).resolve().parents[1] / 'rthooks' / 'pyi_rth_storage.py'
        parent = types.ModuleType('_pyi_rth_utils')
        child = types.ModuleType('_pyi_rth_utils.tempfile')
        child.secure_mkdtemp = Mock(return_value=str(self.os_temp / 'cache'))
        with patch.dict(sys.modules, {'_pyi_rth_utils': parent, '_pyi_rth_utils.tempfile': child}), \
             patch('atexit.register') as cleanup:
            marker = self.marker()
            runpy.run_path(str(hook))
            marker.unlink()
            for flag in (['--managed'], ['--choose-data-dir'], ['--data-dir', str(self.base / 'data')],
                         ['--data-dir=' + str(self.base / 'data')]):
                with patch.object(sys, 'argv', ['App.exe', *flag]):
                    runpy.run_path(str(hook))
        child.secure_mkdtemp.assert_not_called()
        cleanup.assert_not_called()
        self.assertNotIn('MPLCONFIGDIR', os.environ)
        self.assertEqual(list(self.os_temp.iterdir()), [])
        self.assertFalse((self.application / 'AnalyzerData').exists())

    def test_runtime_cache_hook_retains_secure_isolated_cache_for_ordinary_launch(self):
        hook = Path(__file__).resolve().parents[1] / 'rthooks' / 'pyi_rth_storage.py'
        parent = types.ModuleType('_pyi_rth_utils')
        child = types.ModuleType('_pyi_rth_utils.tempfile')
        cache = self.os_temp / 'isolated-matplotlib'
        child.secure_mkdtemp = Mock(return_value=str(cache))
        with patch.dict(sys.modules, {'_pyi_rth_utils': parent, '_pyi_rth_utils.tempfile': child}), \
             patch('atexit.register') as cleanup:
            runpy.run_path(str(hook))
        child.secure_mkdtemp.assert_called_once_with()
        cleanup.assert_called_once_with(shutil.rmtree, str(cache), ignore_errors=True)
        self.assertEqual(os.environ['MPLCONFIGDIR'], str(cache))


if __name__ == '__main__':
    unittest.main()
