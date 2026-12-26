"""Validate and exercise the managed ZIP's real Windows folder executable.

The native check uses the full application self-test twice: first with the
default adjacent AnalyzerData folder, then with an explicit --data-dir. This is
development evidence, not approval under an organization's application policy.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MARKER = {'product': 'Appliance Signal Studio', 'schema': 1, 'mode': 'managed'}
PACKAGE_ROOT = 'ApplianceSignalStudio'
EXECUTABLE_SUFFIXES = {'.exe', '.dll', '.pyd', '.py', '.pyc', '.ps1', '.bat', '.cmd',
                       '.vbs', '.vbe', '.js', '.jse', '.msi', '.msp', '.com', '.scr'}


def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def validate_archive(path):
    """Reject incomplete, ambiguous, or unsafe ZIP layouts before extraction."""
    with zipfile.ZipFile(path) as archive:
        files = {}
        for entry in archive.infolist():
            # ZipInfo normalizes backslashes on Windows (and truncates NULs).
            # Validate the original archive spelling before those aliases hide
            # an unsafe entry from the extraction gate.
            raw = entry.orig_filename
            item = PurePosixPath(raw)
            if ('\\' in raw or ':' in raw or item.is_absolute() or '..' in item.parts
                    or not item.parts or item.parts[0] != PACKAGE_ROOT
                    or raw.rstrip('/') != item.as_posix()
                    or any(part.endswith((' ', '.')) for part in item.parts)
                    or any(ord(character) < 32 for character in raw)):
                raise ValueError('Unexpected or unsafe managed ZIP path: ' + raw)
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError('Managed ZIP must not contain symbolic links')
            if entry.is_dir():
                continue
            key = raw.casefold()
            if key in files:
                raise ValueError('Managed ZIP contains duplicate Windows paths')
            files[key] = entry
        required = {f'{PACKAGE_ROOT}/ApplianceSignalStudio.exe',
                    f'{PACKAGE_ROOT}/managed-deployment.json',
                    f'{PACKAGE_ROOT}/MANAGED_DEPLOYMENT.md'}
        if any(name.casefold() not in files for name in required):
            raise ValueError('Managed ZIP is missing its executable, marker, or deployment guide')
        runtime = f'{PACKAGE_ROOT}/_internal/'.casefold()
        python_dlls = [name for name in files if name.startswith(runtime + 'python3')
                       and '/' not in name[len(runtime):] and name.endswith('.dll')]
        if not python_dlls:
            raise ValueError('Managed ZIP is missing the onedir Python runtime')
        forbidden = (f'{PACKAGE_ROOT}/AnalyzerData/'.casefold(),
                     f'{PACKAGE_ROOT}/SignalStudio_Output/'.casefold())
        if any(name.startswith(forbidden) for name in files):
            raise ValueError('Managed ZIP must not include generated user data')
        marker = json.loads(archive.read(files[f'{PACKAGE_ROOT}/managed-deployment.json'.casefold()]))
        if marker != MARKER:
            raise ValueError('Managed deployment marker does not match the supported contract')
        bad = archive.testzip()
        if bad:
            raise ValueError('Managed ZIP CRC check failed: ' + bad)
        return {'files': len(files), 'bytes': Path(path).stat().st_size, 'sha256': digest(path)}


def same_path(observed, expected):
    return bool(observed) and Path(observed).is_absolute() and Path(observed).resolve() == Path(expected).resolve()


def matplotlib_cache_evidence(data_dir):
    """Require real font-manager cache content produced by rendering in this run."""
    cachedir = Path(data_dir) / 'cache' / 'matplotlib'
    evidence = []
    for path in sorted(cachedir.glob('fontlist-v*.json')):
        try:
            content = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise ValueError('Generated Matplotlib font cache is unreadable') from exc
        if (not isinstance(content, dict) or not isinstance(content.get('_version'), int)
                or not isinstance(content.get('ttflist'), list) or not content['ttflist']):
            raise ValueError('Generated Matplotlib font cache contains no font inventory')
        evidence.append({'file': path.name, 'bytes': path.stat().st_size,
                         'sha256': digest(path), 'fonts': len(content['ttflist'])})
    if not evidence:
        raise ValueError('Managed self-test did not generate a Matplotlib font cache in the selected folder')
    return evidence


def validate_frozen_report(report, *, executable, data_dir, version):
    """Require evidence of a real onedir runtime and the selected storage root."""
    if report.get('ok') is not True or report.get('frozen') is not True:
        raise ValueError('Managed check did not pass inside the frozen application')
    if report.get('managed') is not True or report.get('version') != version:
        raise ValueError('Managed runtime mode or version does not match')
    if not same_path(report.get('executable'), executable):
        raise ValueError('Managed check was produced by another executable')
    if not same_path(report.get('runtime_dir'), Path(executable).parent / '_internal'):
        raise ValueError('Managed runtime must load from its own _internal folder, not Temp extraction')
    if not same_path(report.get('data_dir'), data_dir):
        raise ValueError('Managed application did not use the requested data root')
    root = Path(data_dir).resolve()
    for name in ('settings_dir', 'output_dir', 'cache_dir', 'temp_dir'):
        raw = report.get(name)
        if not raw or not Path(raw).is_absolute() or root not in Path(raw).resolve().parents:
            raise ValueError('Managed storage path is outside its chosen data root: ' + name)
        if not Path(raw).is_dir():
            raise ValueError('Managed storage directory was not initialized: ' + name)
    if not same_path(report['temp_dir'], root / 'Temp'):
        raise ValueError('Application temporary data must use the selected root/Temp')
    if not same_path(report.get('effective_temp_dir'), root / 'Temp'):
        raise ValueError('Python effective temporary directory differs from the selected root/Temp')
    if not same_path(report.get('matplotlib_cache_dir'), root / 'cache' / 'matplotlib'):
        raise ValueError('Matplotlib effective cache differs from the selected data cache')
    matplotlib_cache_evidence(root)
    if report.get('plugins_enabled') is not False or report.get('self_updates_enabled') is not False:
        raise ValueError('Managed mode must disable executable plugins and self-updates')
    modern = report.get('modern', {})
    if modern.get('qt_gui_checked') is not True:
        raise ValueError('Managed validation did not execute the workbench GUI self-test')
    for item in root.rglob('*'):
        if item.is_file() and item.suffix.lower() in EXECUTABLE_SUFFIXES:
            raise ValueError('Managed self-test left executable code in its data directory: ' + str(item))
    return report


def payload_digests(folder):
    """Track approved package files separately from generated adjacent data."""
    return {str(path.relative_to(folder)): digest(path)
            for path in folder.rglob('*') if path.is_file()
            and path.relative_to(folder).parts[0] != 'AnalyzerData'}


def data_digests(folder):
    return {str(path.relative_to(folder)): digest(path)
            for path in folder.rglob('*') if path.is_file()}


def run_frozen(executable, report_path, phase, *, data_dir=None, timeout=300):
    from build_exe import stop_process_tree
    phase.mkdir(parents=True, exist_ok=True)
    report_path.unlink(missing_ok=True)
    environment = dict(os.environ, QT_QPA_PLATFORM='offscreen', PYTHONUTF8='1')
    for key in list(environment):
        if key.startswith('_PYI_') or key in {'_MEIPASS2', 'ANALIZER_SETTINGS_DIR',
                'ANALIZER_OUTPUT_DIR', 'ANALYZER_DATA_DIR', 'ANALIZER_DATA_DIR'}:
            environment.pop(key)
    environment['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    command = [str(executable), '--self-test', '--report', str(report_path)]
    if data_dir is not None:
        command += ['--data-dir', str(data_dir)]
    started = time.monotonic()
    process = None
    timed_out = False
    error = None
    try:
        with (phase / 'stdout.txt').open('wb') as stdout, (phase / 'stderr.txt').open('wb') as stderr:
            process = subprocess.Popen(command, cwd=executable.parent, env=environment,
                                       stdout=stdout, stderr=stderr)
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                stop_process_tree(process)
                raise
        if not report_path.is_file():
            raise RuntimeError(f'Managed self-test produced no report (exit {process.returncode})')
        report = json.loads(report_path.read_text(encoding='utf-8'))
        if process.returncode:
            raise RuntimeError(f'Managed self-test failed (exit {process.returncode}): '
                               + str(report.get('error', 'See self-test.json'))[-2000:])
        return report
    except Exception as exc:
        error = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        (phase / 'process.json').write_text(json.dumps({
            'returncode': process.returncode if process else None,
            'timed_out': timed_out, 'seconds': round(time.monotonic() - started, 3),
            'explicit_data_dir': str(data_dir) if data_dir is not None else None,
            'error': error}, indent=2), encoding='utf-8')


def check(package, output, *, timeout=300):
    from app_version import VERSION
    if sys.platform != 'win32':
        raise RuntimeError('Native managed package startup must be checked on Windows')
    package, output = Path(package).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    summary = {'schema': 1, 'ok': False, 'version': VERSION,
               'classification': 'DEVELOPMENT', 'package': str(package),
               'source_commit': os.environ.get('GITHUB_SHA'),
               'cases': [], 'office_policy_validated': False,
               'limitations': ['No affected office-PC policy test was performed.',
                               'No native interactive folder-chooser test was performed.',
                               'This does not certify all Windows or third-party activity avoids the system drive.']}
    try:
        summary['archive'] = validate_archive(package)
        work = Path(tempfile.mkdtemp(prefix='run-', dir=output))
        deployment = work / 'deployment'
        with zipfile.ZipFile(package) as archive:
            archive.extractall(deployment)
        folder = deployment / PACKAGE_ROOT
        executable = folder / 'ApplianceSignalStudio.exe'
        original = payload_digests(folder)
        cases = [('adjacent', folder / 'AnalyzerData', None),
                 ('selected', work / 'Selected Data', work / 'Selected Data')]
        adjacent_data_before = None
        for name, expected_data, explicit_data in cases:
            phase = work / name
            report = run_frozen(executable, phase / 'self-test.json', phase,
                                data_dir=explicit_data, timeout=timeout)
            validate_frozen_report(report, executable=executable, data_dir=expected_data, version=VERSION)
            if payload_digests(folder) != original:
                raise ValueError('Managed startup changed application runtime files')
            if name == 'selected' and data_digests(folder / 'AnalyzerData') != adjacent_data_before:
                raise ValueError('Custom data-folder launch changed files in the previous adjacent data folder')
            case = {'name': name, 'ok': True,
                'report': str(phase / 'self-test.json'),
                **{key: report[key] for key in ('frozen', 'executable', 'runtime_dir', 'data_dir',
                    'managed', 'version', 'settings_dir', 'output_dir', 'cache_dir', 'temp_dir',
                    'effective_temp_dir', 'matplotlib_cache_dir',
                    'plugins_enabled', 'self_updates_enabled')},
                'matplotlib_cache_files': matplotlib_cache_evidence(expected_data),
                'gui_self_test': report['modern'], 'runtime_payload_unchanged': True}
            if name == 'adjacent':
                adjacent_data_before = data_digests(expected_data)
            else:
                case['previous_adjacent_data_unchanged'] = True
                case['previous_adjacent_data_files'] = len(adjacent_data_before)
            summary['cases'].append(case)
        summary['ok'] = True
        return summary
    except Exception as exc:
        summary['error'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        (output / 'managed-validation.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zip', dest='package', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT / 'build' / 'managed-validation')
    parser.add_argument('--timeout', type=int, default=300)
    args = parser.parse_args()
    result = check(args.package, args.output, timeout=args.timeout)
    print(json.dumps({'ok': result['ok'], 'version': result['version'],
                      'cases': len(result['cases']), 'office_policy_validated': False}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
