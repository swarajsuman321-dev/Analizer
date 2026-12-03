"""Drive the unchanged published 2.5.1 EXE on a disposable Windows CI desktop.

This is a diagnostic, not a replacement release gate or a source-code test.
It compares normal first launch with the same EXE's recovery-workspace launch.
Only synthetic recordings are created; no application modules are imported.
"""
import argparse
import csv
import ctypes
from ctypes import wintypes
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import urllib.request


VERSION = '2.5.1'
ASSET_URL = ('https://github.com/swarajsuman321-dev/Analizer/releases/download/'
             'v2.5.1/ApplianceSignalStudio.exe')
ASSET_SIZE = 155398884
ASSET_SHA256 = '1bf61dacd1fdd270d39f29f362a03a0d315ba29e17341f01e99200d26615007d'
OFFSETS_US = [0, 100000, 200000, 300500, 400500, 500500]
SIGNALS = {'Speed [RPM]': [0, 10, 20, 30, 40, 50],
           'Power [W]': [0, 125, 250, 375, 500, 625]}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2), encoding='utf-8')


def wait_for(description, predicate, timeout=45):
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            value = predicate()
            if value:
                return value
        except (OSError, RuntimeError) as exc:
            last_error = str(exc)
        time.sleep(.25)
    raise TimeoutError(f'Timed out waiting for {description}; last error: {last_error}')


def download_executable(path):
    """Bound the download and verify bytes before allowing any execution."""
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + 180
    request = urllib.request.Request(ASSET_URL, headers={'User-Agent': 'Analyzer-CSV-diagnostic'})
    total = 0
    with urllib.request.urlopen(request, timeout=30) as response, path.open('wb') as stream:
        while chunk := response.read(1024 * 1024):
            total += len(chunk)
            if total > ASSET_SIZE or time.monotonic() > deadline:
                raise ValueError('Published EXE download exceeded its size or time limit')
            stream.write(chunk)
    actual = digest(path)
    if total != ASSET_SIZE or actual != ASSET_SHA256:
        raise ValueError(f'Published EXE identity mismatch: {total} bytes, SHA-256 {actual}')
    return {'url': ASSET_URL, 'bytes': total, 'sha256': actual}


def make_fixture(path):
    origin = datetime(2026, 12, 3, 12, 0, 0, 1000)
    literals = ['="' + (origin + timedelta(microseconds=value)).isoformat(sep=' ') + '"'
                for value in OFFSETS_US]
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['datetime', *SIGNALS])
        writer.writerows(zip(literals, *SIGNALS.values()))
    assert path.read_bytes().startswith(b'\xef\xbb\xbf')
    return literals


def validate_workspace(path, literals, copies):
    """Inspect real GUI-saved arrays independently of the application's parser."""
    import numpy as np
    record = json.loads(path.read_text(encoding='utf-8'))
    assert record['ui']['app_version'] == VERSION, 'Saved application version differs'
    assert len(record['datasets']) == copies, 'Unexpected number of imported recordings'
    assert len(record['channels']) == copies * len(SIGNALS), 'Unexpected signal count'
    companion = Path(record['arrays'])
    assert companion.name == str(companion), 'Workspace companion is not adjacent'
    expected_x = np.array(OFFSETS_US, dtype=float) / 60e6
    values = {}
    datasets = {dataset['id']: dataset for dataset in record['datasets']}
    for dataset in datasets.values():
        assert dataset['columns'][0].lstrip('\ufeff').strip() == 'datetime'
        assert len(dataset['cells']) == len(literals), 'Timestamp rows were lost'
        assert [row[0] for row in dataset['cells']] == [
            {'type': 'string', 'value': value} for value in literals
        ], 'Original timestamp strings changed'
    with np.load(path.parent / companion, allow_pickle=False) as arrays:
        for channel in record['channels']:
            assert channel['dataset_id'] in datasets
            assert channel['coordinate_kind'] == 'time', 'CSV imported as sample coordinates'
            assert channel['coordinate_unit'] == 'min', 'Unexpected coordinate units'
            assert channel['name'] in SIGNALS, 'Timestamp became a measurement channel'
            assert channel['attributes']['projection_rows'] == len(literals)
            x = arrays[channel['id'] + '_x']
            y = arrays[channel['id'] + '_y']
            np.testing.assert_allclose(x, expected_x, rtol=0, atol=1e-12,
                                       err_msg='Fresh CSV sampling intervals are incorrect')
            np.testing.assert_array_equal(y, SIGNALS[channel['name']])
            values[channel['id']] = {'name': channel['name'], 'x': x.tolist(), 'y': y.tolist()}
    plotted = {channel_id for view in record['views'] for pane in view['panes']
               for channel_id in pane.get('ids', [])}
    assert plotted == set(values), 'Not every imported signal is plotted'
    return {'recordings': copies, 'channels': len(values), 'rows_per_channel': len(literals),
            'coordinate_kind': 'time', 'coordinate_unit': 'min',
            'span_seconds': OFFSETS_US[-1] / 1e6, 'values': values}


def process_image(pid):
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    try:
        image = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(image))
        return Path(image.value).resolve() if kernel.QueryFullProcessImageNameW(
            handle, 0, image, ctypes.byref(size)) else None
    finally:
        kernel.CloseHandle(handle)


class NativeSession:
    def __init__(self, executable, output, environment, label, restore=None):
        from pywinauto import Desktop
        self.desktop = Desktop(backend='win32')
        self.output, self.label, self.executable = output, label, executable
        self.command = [str(executable)] + (['--restore', str(restore)] if restore else [])
        self.streams = [(output / f'{label}-{name}.txt').open('wb') for name in ('stdout', 'stderr')]
        self.process = subprocess.Popen(self.command, cwd=executable.parent, env=environment,
                                        stdout=self.streams[0], stderr=self.streams[1])
        self.window = None

    def windows(self):
        # The output/runtime directory was required to be empty before download,
        # so this exact executable path cannot belong to a previous test run.
        return [window for window in self.desktop.windows(visible_only=True)
                if process_image(window.process_id()) == self.executable]

    def start(self):
        def main_window():
            if self.process.poll() is not None:
                raise RuntimeError(f'EXE exited with code {self.process.returncode}')
            return next((window for window in self.windows()
                         if window.window_text().startswith('Appliance Signal Studio')
                         and window.window_text().endswith(VERSION)), None)
        self.window = wait_for('the versioned workbench window', main_window, 90)
        image = process_image(self.window.process_id())
        assert image == self.executable, f'Unexpected running executable: {image}'
        self.window.set_focus()
        self.idle()
        return {'label': self.label, 'command': self.command,
                'title': self.window.window_text(), 'pid': self.window.process_id(),
                'bootloader_pid': self.process.pid, 'executable': str(image)}

    def idle(self):
        from pywinauto import Desktop
        ui = Desktop(backend='uia').window(handle=self.window.handle)
        idle_since = None
        def ready():
            nonlocal idle_since
            for window in self.windows():
                if window.window_text() == 'Action could not complete':
                    raise AssertionError('The application displayed an operation error')
            buttons = ui.descendants(control_type='Button')
            if not buttons:
                return False  # Absence of a readable Qt tree is not evidence of readiness.
            busy = any(button.window_text() == 'Cancel operation' and button.is_visible()
                       for button in buttons)
            if busy:
                idle_since = None
                return False
            idle_since = idle_since or time.monotonic()
            return time.monotonic() - idle_since >= 2
        wait_for('the workbench operation to finish', ready)

    def file_dialog(self, shortcut, caption, path):
        from pywinauto.keyboard import send_keys
        self.idle()
        self.window.type_keys(shortcut)
        dialog = wait_for(caption, lambda: next((window for window in self.windows()
                         if window.window_text() == caption and window.class_name() == '#32770'), None))
        # English Windows common dialogs expose File name via Alt+N. Inspect
        # the resulting native focus before writing; never type into a search box.
        dialog.type_keys('%n')
        edit = dialog.get_focus()
        user = ctypes.windll.user32
        user.IsChild.argtypes = [wintypes.HWND, wintypes.HWND]
        user.IsChild.restype = wintypes.BOOL
        assert edit is not None and edit.class_name() == 'Edit' and user.IsChild(
            dialog.handle, edit.handle), 'File name edit did not receive focus'
        edit.set_edit_text(str(path.resolve()))
        assert edit.window_text() == str(path.resolve()), 'File name entry did not match'
        send_keys('{ENTER}')
        wait_for(caption + ' to close', lambda: not any(w.handle == dialog.handle for w in self.windows()))
        self.idle()

    def save(self, path):
        assert not path.exists(), 'Diagnostic must not overwrite a prior workspace'
        self.file_dialog('^s', 'Save portable workspace', path)
        def complete():
            if not path.is_file():
                return False
            record = json.loads(path.read_text(encoding='utf-8'))
            return (path.parent / record['arrays']).is_file()
        wait_for('the saved workspace and NPZ', complete)

    def capture(self, name):
        """Keep evidence bounded and restricted to this synthetic app process."""
        from pywinauto import Desktop
        errors = []
        for index, window in enumerate(self.windows()[:4]):
            prefix = self.output / f'{name}-{index}'
            try:
                screenshot = window.capture_as_image()
                screenshot.thumbnail((1600, 1000))
                screenshot.save(prefix.with_suffix('.png'))
            except Exception as exc:
                errors.append(str(exc))
            for backend in ('win32', 'uia'):
                try:
                    root = Desktop(backend=backend).window(handle=window.handle).wrapper_object()
                    pending, rows = [(root, 0)], []
                    while pending and len(rows) < 180:
                        control, depth = pending.pop(0)
                        rows.append({'depth': depth, 'class': control.class_name(),
                                     'text': control.window_text()[:300], 'visible': control.is_visible()})
                        if depth < 4:
                            pending.extend((child, depth + 1) for child in control.children()[:60])
                    write_json(Path(str(prefix) + f'-{backend}.json'), rows)
                except Exception as exc:
                    errors.append(str(exc))
        if errors:
            write_json(self.output / f'{name}-capture-errors.json', errors)

    def close(self):
        try:
            if self.window is not None and self.process.poll() is None:
                self.window.post_message(0x0010)  # WM_CLOSE, without blocking on a busy UI.
            try:
                self.process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                pids = {self.process.pid}
                if self.window is not None:
                    pids.add(self.window.process_id())
                for pid in sorted(pids):
                    if process_image(pid) == self.executable:
                        subprocess.run(['taskkill.exe', '/PID', str(pid), '/T', '/F'],
                                       capture_output=True, timeout=15, check=False)
                self.process.wait(timeout=10)
        finally:
            for stream in self.streams:
                stream.close()
            for path in self.output.glob(f'{self.label}-*.txt'):
                if path.stat().st_size > 100000:
                    path.write_bytes(path.read_bytes()[-100000:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('build/fresh-csv-download'))
    args = parser.parse_args()
    if sys.platform != 'win32' or os.environ.get('GITHUB_ACTIONS') != 'true':
        parser.error('Run only on a disposable Windows GitHub Actions runner.')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error('Output must be an empty directory so settings are demonstrably fresh.')
    result = {'schema': 1, 'ok': False, 'version': VERSION,
              'started_at_utc': datetime.now(timezone.utc).isoformat(), 'launches': [], 'checks': {},
              'scope': 'Published standalone EXE; normal first launch versus recovery launch',
              'limitations': ['Synthetic CSV only; no claim about an unavailable user recording.',
                              'Recovery launch is not a complete 2.5.0-to-2.5.1 updater transaction.',
                              'UI automation failures are diagnostic failures, not proven parser defects.']}
    session = None
    try:
        executable = output / 'runtime' / 'ApplianceSignalStudio.exe'
        result['asset'] = download_executable(executable)
        fixture = output / 'synthetic-bom-datetime.csv'
        literals = make_fixture(fixture)
        original_hash = digest(fixture)
        environment = {key: value for key, value in os.environ.items()
                       if not key.upper().startswith('_PYI_') and key.upper() != '_MEIPASS2'}
        environment.update({'ANALIZER_SETTINGS_DIR': str(output / 'isolated' / 'settings'),
                            'ANALIZER_OUTPUT_DIR': str(output / 'isolated' / 'outputs'),
                            'APPDATA': str(output / 'isolated' / 'appdata'),
                            'LOCALAPPDATA': str(output / 'isolated' / 'localappdata'),
                            'MPLCONFIGDIR': str(output / 'isolated' / 'matplotlib'),
                            'QT_QPA_PLATFORM': 'windows'})
        environment.pop('PYINSTALLER_RESET_ENVIRONMENT', None)
        session = NativeSession(executable, output, environment, 'fresh')
        result['launches'].append(session.start())
        assert session.command == [str(executable)], 'First launch must have no recovery arguments'
        empty = output / 'fresh-empty.json'
        session.save(empty)
        record = json.loads(empty.read_text(encoding='utf-8'))
        assert not record['channels'] and not record['datasets'], 'First launch was not empty'
        result['checks']['empty_first_launch'] = True
        session.file_dialog('^o', 'Open recordings', fixture)
        fresh = output / 'fresh-import.json'
        session.save(fresh)
        first = validate_workspace(fresh, literals, 1)
        result['checks']['fresh_import'] = first
        session.capture('fresh-import')
        session.close()
        session = None
        session = NativeSession(executable, output, environment, 'recovery', restore=fresh)
        result['launches'].append(session.start())
        restored = output / 'restored.json'
        session.save(restored)
        restored_values = validate_workspace(restored, literals, 1)
        assert restored_values == first, 'Recovery changed the imported timestamps or readings'
        result['checks']['restored_values_equal'] = True
        session.file_dialog('^o', 'Open recordings', fixture)
        reopened = output / 'recovery-reopened.json'
        session.save(reopened)
        second = validate_workspace(reopened, literals, 2)
        assert all(second['values'][key] == value for key, value in first['values'].items())
        result['checks']['reopened_after_recovery'] = second
        assert digest(fixture) == original_hash, 'Original synthetic CSV bytes changed'
        result['checks']['source_bytes_unchanged'] = original_hash
        session.capture('recovery-reopened')
        result['ok'] = True
    except Exception:
        result['error'] = traceback.format_exc()
        if session is not None:
            try:
                session.capture('failure')
            except Exception as exc:
                result['capture_error'] = str(exc)
    finally:
        if session is not None:
            try:
                session.close()
            except Exception as exc:
                result['ok'] = False
                result['cleanup_error'] = str(exc)
        result['finished_at_utc'] = datetime.now(timezone.utc).isoformat()
        write_json(output / 'diagnostic.json', result)
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
