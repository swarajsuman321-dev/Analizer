"""Managed delivery must retain real runtime files and verifiable storage paths."""
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import build_exe
from scripts.check_managed_package import MARKER, validate_archive, validate_frozen_report


class ManagedPackageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        # Windows TEMP may use an 8.3 alias; production paths are canonicalized.
        self.root = Path(self.temporary.name).resolve()
        self.source = self.root / 'ordinary' / 'ApplianceSignalStudio'
        (self.source / '_internal').mkdir(parents=True)
        (self.source / 'ApplianceSignalStudio.exe').write_bytes(b'MZ-test-runtime')
        (self.source / '_internal' / 'python312.dll').write_bytes(b'MZ-test-python')
        (self.source / '_internal' / 'unchanged.data').write_bytes(b'preserve bundled resource')
        self.destination = self.root / 'managed' / 'ApplianceSignalStudio'
        self.archive = self.root / 'ApplianceSignalStudio_Managed.zip'

    def package(self):
        return build_exe.create_managed_package(self.source, destination=self.destination,
                                                 archive_path=self.archive)

    def test_package_keeps_the_ordinary_distribution_and_runtime_bytes_unchanged(self):
        before = {path.relative_to(self.source): path.read_bytes()
                  for path in self.source.rglob('*') if path.is_file()}
        self.assertEqual(self.package(), self.archive)
        self.assertFalse((self.source / 'managed-deployment.json').exists())
        after = {path.relative_to(self.source): path.read_bytes()
                 for path in self.source.rglob('*') if path.is_file()}
        self.assertEqual(before, after)
        with zipfile.ZipFile(self.archive) as archive:
            for name, content in before.items():
                self.assertEqual(archive.read('ApplianceSignalStudio/' + name.as_posix()), content)
            self.assertEqual(json.loads(archive.read('ApplianceSignalStudio/managed-deployment.json')), MARKER)
        self.assertEqual(validate_archive(self.archive)['files'], len(before) + 2)

    def test_a_lone_portable_exe_cannot_be_relabelled_as_a_managed_folder_build(self):
        (self.source / '_internal' / 'python312.dll').unlink()
        with self.assertRaisesRegex(ValueError, 'onedir Python runtime'):
            self.package()

    def test_existing_user_data_is_not_silently_shipped_with_the_runtime(self):
        (self.source / 'AnalyzerData').mkdir()
        (self.source / 'AnalyzerData' / 'private.csv').write_text('private fixture', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'fresh runtime'):
            self.package()

    def test_staging_may_not_overwrite_or_nest_inside_original_runtime(self):
        for destination in (self.source, self.source / 'managed', self.source.parent):
            with self.subTest(destination=destination), self.assertRaisesRegex(ValueError, 'separate'):
                build_exe.create_managed_package(self.source, destination=destination,
                                                 archive_path=self.archive)
        self.assertTrue((self.source / 'ApplianceSignalStudio.exe').is_file())

    def test_archive_validation_rejects_unsafe_and_duplicate_windows_paths(self):
        for unsafe in ('../escape.exe', 'ApplianceSignalStudio/../escape.exe',
                       'ApplianceSignalStudio\\escape.exe',
                       'ApplianceSignalStudio//escape.exe',
                       'ApplianceSignalStudio/escape.exe ',
                       'ApplianceSignalStudio/APPLIANCESIGNALSTUDIO.EXE'):
            with self.subTest(path=unsafe):
                self.package()
                with zipfile.ZipFile(self.archive, 'a') as archive:
                    entry = zipfile.ZipInfo()
                    # Preserve the deliberately malformed archive spelling:
                    # ZipInfo(unsafe) itself normalizes separators on Windows.
                    entry.filename = entry.orig_filename = unsafe
                    archive.writestr(entry, b'executable')
                with zipfile.ZipFile(self.archive) as archive:
                    self.assertEqual(archive.infolist()[-1].orig_filename, unsafe)
                with self.assertRaises(ValueError):
                    validate_archive(self.archive)

    def test_archive_validation_rejects_an_unrecognized_managed_marker(self):
        self.package()
        replacement = self.root / 'invalid.zip'
        with zipfile.ZipFile(self.archive) as source, zipfile.ZipFile(replacement, 'w') as target:
            for entry in source.infolist():
                content = source.read(entry)
                if entry.filename.endswith('/managed-deployment.json'):
                    content = json.dumps({**MARKER, 'mode': 'ordinary'}).encode()
                target.writestr(entry, content)
        with self.assertRaisesRegex(ValueError, 'marker'):
            validate_archive(replacement)


class ManagedRuntimeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.executable = self.root / 'runtime' / 'ApplianceSignalStudio.exe'
        self.executable.parent.mkdir()
        self.executable.write_bytes(b'MZ-test-runtime')
        (self.executable.parent / '_internal').mkdir()
        self.data = self.root / 'selected data'
        self.report = {'ok': True, 'frozen': True, 'managed': True, 'version': '9.0.1',
            'executable': str(self.executable),
            'runtime_dir': str(self.executable.parent / '_internal'),
            'data_dir': str(self.data), 'plugins_enabled': False, 'self_updates_enabled': False,
            'modern': {'qt_gui_checked': True}}
        for key, name in (('settings_dir', 'settings'), ('output_dir', 'output'),
                          ('cache_dir', 'cache'), ('temp_dir', 'Temp')):
            path = self.data / name
            path.mkdir(parents=True)
            self.report[key] = str(path)
        cache = self.data / 'cache' / 'matplotlib'
        cache.mkdir()
        self.fontlist = cache / 'fontlist-v390.json'
        self.fontlist.write_text(json.dumps({'_version': 390,
            'ttflist': [{'fname': 'synthetic.ttf', 'name': 'Synthetic'}]}), encoding='utf-8')
        self.report.update(effective_temp_dir=str(self.data / 'Temp'),
                           matplotlib_cache_dir=str(cache))

    def validate(self, report=None):
        return validate_frozen_report(self.report if report is None else report,
            executable=self.executable, data_dir=self.data, version='9.0.1')

    def test_matching_frozen_folder_runtime_and_selected_data_are_accepted(self):
        self.assertIs(self.validate(), self.report)

    def test_temp_extraction_cannot_pass_a_folder_runtime_check(self):
        for runtime in (self.root / 'Temp' / '_MEI123', self.executable.parent, Path('relative')):
            with self.subTest(runtime=runtime), self.assertRaisesRegex(ValueError, 'runtime must load'):
                self.validate({**self.report, 'runtime_dir': str(runtime)})

    def test_a_different_or_source_executable_and_old_version_are_rejected(self):
        for change in ({'frozen': False}, {'executable': str(self.root / 'python.exe')},
                       {'version': '8.0.0'}, {'managed': False}, {'ok': False},
                       {'modern': {}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.validate({**self.report, **change})

    def test_every_mutable_storage_location_must_remain_in_the_selected_root(self):
        for key in ('settings_dir', 'output_dir', 'cache_dir', 'temp_dir'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'outside'):
                self.validate({**self.report, key: str(self.root / 'unselected')})

    def test_calculated_paths_cannot_hide_different_effective_library_locations(self):
        for key in ('effective_temp_dir', 'matplotlib_cache_dir'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'effective'):
                self.validate({**self.report, key: str(self.root / 'unselected')})

    def test_declared_matplotlib_location_requires_generated_font_cache_content(self):
        self.fontlist.unlink()
        with self.assertRaisesRegex(ValueError, 'generate a Matplotlib font cache'):
            self.validate()
        self.fontlist.write_text('{}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'no font inventory'):
            self.validate()

    def test_managed_plugins_and_self_updates_must_both_be_disabled(self):
        for key in ('plugins_enabled', 'self_updates_enabled'):
            for value in (True, None):
                with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, 'disable'):
                    self.validate({**self.report, key: value})

    def test_generated_user_data_may_not_contain_an_executable_payload(self):
        (self.data / 'Temp' / 'unexpected.dll').write_bytes(b'MZ-test-payload')
        with self.assertRaisesRegex(ValueError, 'executable code'):
            self.validate()


if __name__ == '__main__':
    unittest.main()
