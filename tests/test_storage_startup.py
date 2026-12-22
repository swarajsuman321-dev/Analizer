"""Relocated profiles and denied user folders must not hide startup failures."""
import ctypes
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PySide6 import QtCore

import app_storage
from app_lifecycle import prepare_user_data, settings_directory
from app_output import output_directory
import windows_entry


class StorageStartupTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.exe = self.root / 'relocated desktop' / 'Signal Studio' / 'ApplianceSignalStudio.exe'
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(b'synthetic application fixture')
        self.roaming = self.root / 'redirected roaming'
        self.local = self.root / 'local data'
        self.documents = self.root / 'redirected documents'
        self.preferred = self.roaming / 'ApplianceSignalStudio'
        self.fallback = self.exe.parent / 'SignalStudio_Data'
        self.original_tempfile = tempfile.TemporaryFile
        for context in (
            patch.dict(os.environ, {'APPDATA': str(self.roaming), 'LOCALAPPDATA': str(self.local),
                                    'ANALIZER_SETTINGS_DIR': '', 'ANALIZER_OUTPUT_DIR': ''}),
            patch('sys.frozen', True, create=True),
            patch('sys.executable', str(self.exe)),
            patch('pathlib.Path.home', return_value=self.root / 'profile'),
            patch('app_installation.installed_root', return_value=None),
            patch('app_lifecycle.registry_installations', return_value=[]),
            patch('PySide6.QtCore.QStandardPaths.writableLocation', side_effect=self.qt_folder),
        ):
            self.enterContext(context)

    def qt_folder(self, location):
        if location == QtCore.QStandardPaths.StandardLocation.DocumentsLocation:
            return str(self.documents)
        return str(self.local / 'ApplianceSignalStudio')

    def deny_writes(self, *roots):
        def temporary(*args, **kwargs):
            directory = Path(kwargs['dir'])
            if any(directory == root or directory.is_relative_to(root) for root in roots):
                raise PermissionError('Synthetic write denial')
            return self.original_tempfile(*args, **kwargs)
        return patch('app_storage.tempfile.TemporaryFile', side_effect=temporary)

    def test_writable_roaming_settings_stay_in_place(self):
        self.preferred.mkdir(parents=True)
        config = self.preferred / 'channel-settings.json'
        config.write_text('{"original": true}', encoding='utf-8')
        self.assertEqual(settings_directory(), self.preferred)
        self.assertEqual(config.read_text(encoding='utf-8'), '{"original": true}')
        self.assertFalse(self.fallback.exists())

    def test_denied_roaming_uses_durable_storage_beside_standalone(self):
        with self.deny_writes(self.preferred):
            self.assertEqual(settings_directory(), self.fallback)
        # Restored permissions must not switch a running session's settings.
        self.assertEqual(settings_directory(), self.fallback)

    def test_file_in_place_of_roaming_folder_does_not_stop_preparation(self):
        self.roaming.write_text('Synthetic unavailable profile location', encoding='utf-8')
        notices = []
        prepare_user_data(notices=notices)
        self.assertEqual(settings_directory(), self.fallback)
        self.assertTrue(any(str(self.fallback) in notice for notice in notices))
        self.assertTrue(self.roaming.is_file())

    def test_readable_previous_settings_are_copied_without_overwriting(self):
        (self.preferred / 'templates').mkdir(parents=True)
        original = self.preferred / 'templates' / 'reviewed.json'
        original.write_text('original reviewed template', encoding='utf-8')
        history = self.preferred / 'dialog-history.json'
        history.write_text('{"version": 1}', encoding='utf-8')
        (self.fallback / 'templates').mkdir(parents=True)
        current = self.fallback / 'templates' / original.name
        current.write_text('newer alternate template', encoding='utf-8')
        with self.deny_writes(self.preferred):
            prepare_user_data(notices=[])
        self.assertEqual(original.read_text(encoding='utf-8'), 'original reviewed template')
        self.assertEqual(current.read_text(encoding='utf-8'), 'newer alternate template')
        self.assertEqual((self.fallback / history.name).read_bytes(), history.read_bytes())
        imported = list((self.fallback / 'legacy-imports').rglob(original.name))
        self.assertEqual(len(imported), 1)
        self.assertEqual(imported[0].read_bytes(), original.read_bytes())

    def test_denied_roaming_and_executable_folder_use_redirected_documents(self):
        with self.deny_writes(self.preferred, self.exe.parent):
            self.assertEqual(settings_directory(), self.documents / 'ApplianceSignalStudio')
        self.assertFalse((self.root / 'profile' / 'Documents').exists())

    def test_installed_runtime_never_receives_fallback_personal_settings(self):
        with patch('app_installation.installed_root', return_value=self.root / 'installation'), self.deny_writes(self.preferred):
            self.assertEqual(settings_directory(), self.documents / 'ApplianceSignalStudio')
        self.assertFalse(self.fallback.exists())

    def test_explicit_unwritable_settings_are_reported_without_changing_destination(self):
        selected = self.root / 'explicit settings'
        with patch.dict(os.environ, {'ANALIZER_SETTINGS_DIR': str(selected)}), self.deny_writes(selected):
            with self.assertRaisesRegex(OSError, 'configured settings'):
                settings_directory()
        self.assertFalse(self.fallback.exists())
        self.assertFalse(self.preferred.exists())

    def test_settings_and_output_overrides_remain_separate(self):
        settings = self.root / 'chosen settings'
        output = self.root / 'chosen reports'
        with patch.dict(os.environ, {'ANALIZER_SETTINGS_DIR': str(settings), 'ANALIZER_OUTPUT_DIR': str(output)}):
            self.assertEqual(settings_directory(), settings)
            self.assertEqual(output_directory(), output)
        with patch.dict(os.environ, {'ANALIZER_OUTPUT_DIR': str(output)}):
            self.assertEqual(settings_directory(), output)

    def test_missing_home_does_not_prevent_standalone_fallback(self):
        with patch.dict(os.environ, {'APPDATA': ''}), patch('pathlib.Path.home', side_effect=RuntimeError('No home')):
            self.assertEqual(settings_directory(), self.fallback)

    def test_all_default_settings_denied_report_attempted_locations(self):
        with self.deny_writes(self.root):
            with self.assertRaises(OSError) as failure:
                settings_directory()
        for directory in (self.preferred, self.fallback, self.documents):
            self.assertIn(str(directory), str(failure.exception))

    def test_standalone_output_follows_executable_then_redirected_documents(self):
        self.assertEqual(output_directory(), self.exe.parent / 'SignalStudio_Output')
        with self.deny_writes(self.exe.parent):
            self.assertEqual(output_directory(), self.documents / 'SignalStudio_Output')
        self.assertFalse((self.root / 'profile' / 'Documents').exists())

    def test_update_cache_falls_back_to_selected_settings_and_retains_edition(self):
        with self.deny_writes(self.preferred, self.local):
            for kind in ('portable', 'portable-zip', 'installer'):
                self.assertEqual(app_storage.update_directory(kind), self.fallback / 'updates' / kind)

    def test_unavailable_legacy_location_does_not_prevent_other_imports(self):
        unavailable = self.root / 'old inaccessible installation'
        local_template = self.local / 'ApplianceSignalStudio' / 'templates' / 'reviewed.json'
        local_template.parent.mkdir(parents=True)
        local_template.write_text('reviewed fixture', encoding='utf-8')
        original_is_dir = Path.is_dir
        def is_dir(path):
            if path == unavailable:
                raise PermissionError('Synthetic unreadable previous installation')
            return original_is_dir(path)
        notices = []
        with patch('app_lifecycle.registry_installations', return_value=[unavailable]), patch('pathlib.Path.is_dir', new=is_dir):
            prepare_user_data(notices=notices)
        self.assertEqual((self.preferred / 'templates' / local_template.name).read_bytes(), local_template.read_bytes())
        self.assertTrue(any(str(unavailable) in notice for notice in notices))

    def test_denied_log_folder_retains_full_original_error_in_alternate_log(self):
        self.local.write_text('Synthetic unavailable log location', encoding='utf-8')
        details = 'Traceback (synthetic fixture)\nPermissionError: original startup failure'
        with patch('sys.platform', 'win32'), patch.object(ctypes, 'windll', create=True) as dll:
            windows_entry.startup_error(details)
        message = dll.user32.MessageBoxW.call_args.args[1]
        log = self.fallback / 'diagnostics' / 'startup-error.log'
        self.assertEqual(log.read_text(encoding='utf-8'), details)
        self.assertIn(str(log), message)
        self.assertIn('PermissionError: original startup failure', message)

    def test_no_writable_logs_still_displays_original_exception(self):
        details = 'Traceback (synthetic fixture)\nImportError: example dependency failed'
        with patch('app_storage.startup_log_directories', return_value=iter([self.root / 'unwritable'])), patch('pathlib.Path.mkdir', side_effect=PermissionError('Synthetic denial')), patch('sys.platform', 'win32'), patch.object(ctypes, 'windll', create=True) as dll:
            windows_entry.startup_error(details)
        message = dll.user32.MessageBoxW.call_args.args[1]
        self.assertIn(details, message)
        self.assertIn('could not be saved', message)
        self.assertNotIn('Run the diagnostic build', message)

    def test_failure_to_load_logging_helper_does_not_hide_original_exception(self):
        details = 'ImportError: original dependency failure'
        with patch.dict(sys.modules, {'app_storage': None}), patch('sys.platform', 'win32'), patch.object(ctypes, 'windll', create=True) as dll:
            windows_entry.startup_error(details)
        self.assertIn(details, dll.user32.MessageBoxW.call_args.args[1])

    def test_update_failure_signalling_cannot_replace_original_startup_error(self):
        with patch('sys.argv', ['ApplianceSignalStudio.exe']), patch('app_installation.hold_application_mutex'), patch('main.run', side_effect=ValueError('original startup failure')), patch('app_update_transaction.acknowledge_failure', side_effect=OSError('secondary failure')), patch('windows_entry.startup_error') as error:
            self.assertEqual(windows_entry.entry_main(), 1)
        self.assertIn('ValueError: original startup failure', error.call_args.args[0])


if __name__ == '__main__':
    unittest.main()
