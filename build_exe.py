"""Build and check native Windows executables in a dedicated virtual environment."""
import argparse
import codecs
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import zipfile

PROJECT = Path(__file__).resolve().parent
BUILD = PROJECT / 'build'
DIST = PROJECT / 'dist'


def configure_console():
    # Windows redirected consoles otherwise default to cp1252. Build output and
    # test failures contain channel units and labels that must survive intact.
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8',errors='backslashreplace')


def stop_process_tree(process):
    """Stop a timed-out native test and its frozen-runtime descendants."""
    if sys.platform == 'win32':
        try:
            subprocess.run(['taskkill.exe', '/PID', str(process.pid), '/T', '/F'],
                           timeout=30, capture_output=True, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass
    if process.poll() is None:
        process.kill()
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        # The caller still reports the original phase timeout and preserves the
        # output file. A blocked OS process must not defeat that finite bound.
        pass


def run_bounded(command, environment, timeout):
    """Spool test output durably while supervising a finite process lifetime.

    A blocking pipe line iterator cannot enforce a deadline when a test stops
    printing. The child writes directly to the log; this supervisor tails the
    regular file without a reader thread or an inherited pipe keeping it alive.
    """
    path = BUILD/'build.log'
    decoder = codecs.getincrementaldecoder('utf-8')(errors='replace')
    with path.open('ab', buffering=0) as log, path.open('rb') as reader:
        reader.seek(log.tell())
        process = subprocess.Popen(command, cwd=PROJECT, env=environment, stdout=log,
                                   stderr=subprocess.STDOUT)
        deadline = time.monotonic()+timeout
        def pump(*, final=False):
            chunk = reader.read()
            value = decoder.decode(chunk, final=final)
            if value:
                print(value, end='', flush=True)
        while process.poll() is None:
            pump()
            if time.monotonic() >= deadline:
                stop_process_tree(process)
                pump(final=True)
                raise subprocess.TimeoutExpired(command, timeout)
            time.sleep(.05)
        pump(final=True)
        if process.returncode:
            raise RuntimeError(f'Command exited with {process.returncode}. See build/build.log.')


def run(command, *, env=None, timeout=None):
    configure_console()
    env={**os.environ,**(env or {}),'PYTHONIOENCODING':'utf-8','PYTHONUTF8':'1'}
    BUILD.mkdir(exist_ok=True)
    print('\nRunning: ' + subprocess.list2cmdline([str(v) for v in command]), flush=True)
    if timeout is not None:
        return run_bounded(command, env, timeout)
    with (BUILD / 'build.log').open('a', encoding='utf-8') as log:
        process = subprocess.Popen(command, cwd=PROJECT, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
        for line in process.stdout:
            print(line, end='', flush=True)
            log.write(line)
        result = process.wait()
    if result:
        raise RuntimeError(f'Command exited with {result}. See build/build.log.')


def check_bundle(executable, mode, *, env=None):
    report = BUILD / f'{mode}_smoke_report.json'
    report.unlink(missing_ok=True)
    process = subprocess.run([str(executable), '--self-test', '--report', str(report)],
                             cwd=executable.parent, timeout=180, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env)
    if not report.exists():
        raise RuntimeError(f'{mode} EXE did not write its self-test report (exit {process.returncode}). '
                           'Run build_debug.bat to diagnose the startup error.')
    data = json.loads(report.read_text(encoding='utf-8'))
    if process.returncode or not data.get('ok'):
        raise RuntimeError(f'{mode} EXE failed its self-test. See {report}.')
    print(f'{mode} EXE self-test passed.', flush=True)


def build(mode, *, check=True):
    env = dict(os.environ, ANALYZER_BUILD_MODE=mode)
    destination = DIST if mode == 'onefile' else DIST / mode
    run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
         '--workpath', str(BUILD / mode), '--distpath', str(destination),
         str(PROJECT / 'ApplianceSignalStudio.spec')], env=env, timeout=1200)
    executable = (destination / 'ApplianceSignalStudio.exe' if mode == 'onefile'
                  else destination / 'ApplianceSignalStudio' / 'ApplianceSignalStudio.exe')
    if not executable.is_file():
        raise RuntimeError(f'Expected executable was not created: {executable}')
    if check:
        check_bundle(executable, mode)
    if mode == 'onefile':
        from unittest.mock import patch
        from app_updates import restart_environment
        # Reproduce a same-path updater restart after the old _MEI is gone.
        # Public reset must override the inherited worker-process state before
        # Python itself loads; a normal source self-test cannot detect this bug.
        stale = dict(_PYI_APPLICATION_HOME_DIR=str(BUILD / 'deleted-old-MEI'),
                     _PYI_ARCHIVE_FILE=str(executable.resolve()),
                     _PYI_PARENT_PROCESS_LEVEL='1', _MEIPASS2=str(BUILD / 'deleted-old-MEI'))
        with patch.dict(os.environ, stale):
            env = restart_environment()
        check_bundle(executable, 'onefile_restart', env=env)
    return executable


def create_managed_package(source=None, *, destination=None, archive_path=None):
    """Package the genuine folder runtime without changing the ordinary edition.

    The marker selects application behavior; it does not grant Windows policy
    permission. Runtime files retain their PyInstaller onedir layout.
    """
    source = Path(source or DIST / 'onedir' / 'ApplianceSignalStudio').resolve()
    destination = Path(destination or DIST / 'managed' / 'ApplianceSignalStudio').resolve()
    archive_path = Path(archive_path or DIST / 'ApplianceSignalStudio_Managed.zip').resolve()
    if destination == source or source in destination.parents or destination in source.parents:
        raise ValueError('Managed staging must be separate from the original runtime')
    if not (source / 'ApplianceSignalStudio.exe').is_file():
        raise ValueError('Managed package requires the built folder executable')
    if not list((source / '_internal').glob('python3*.dll')):
        raise ValueError('Managed package requires the onedir Python runtime in _internal')
    if (source / 'managed-deployment.json').exists():
        raise ValueError('Use an unmodified onedir build as the managed package source')
    if any(path.is_symlink() for path in source.rglob('*')):
        raise ValueError('Managed runtime must not contain symlinked payload files')
    for name in ('AnalyzerData', 'SignalStudio_Output'):
        if (source / name).exists():
            raise ValueError('Package a fresh runtime before creating user data: ' + name)
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination)
    marker = {'product': 'Appliance Signal Studio', 'schema': 1, 'mode': 'managed'}
    (destination / 'managed-deployment.json').write_text(
        json.dumps(marker, indent=2) + '\n', encoding='utf-8')
    shutil.copyfile(PROJECT / 'docs' / 'MANAGED_DEPLOYMENT.md', destination / 'MANAGED_DEPLOYMENT.md')
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(destination.rglob('*')):
            if path.is_file():
                archive.write(path, Path('ApplianceSignalStudio') / path.relative_to(destination))
    return archive_path


def main():
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('both', 'onedir', 'onefile', 'debug', 'managed'), default='both')
    parser.add_argument('--skip-install', action='store_true', help='Use already-installed build dependencies.')
    args = parser.parse_args()
    if sys.platform != 'win32':
        parser.exit(1, 'Build this project on Windows. PyInstaller cannot generate a Windows EXE from Linux.\n')
    if platform.python_implementation() != 'CPython' or sys.maxsize <= 2**32:
        parser.exit(1, 'Use standard 64-bit CPython, preferably Python 3.12.\n')
    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        parser.exit(1, 'Use Python 3.11, 3.12 or 3.13. Python 3.12 is the reviewed runtime.\n')
    if sys.prefix == sys.base_prefix:
        parser.exit(1, 'Double-click build_windows.bat to build inside the dedicated virtual environment.\n')
    BUILD.mkdir(exist_ok=True)
    (BUILD / 'build.log').write_text('Appliance Signal Studio Windows build\n', encoding='utf-8')
    try:
        if not args.skip_install:
            run([sys.executable, '-m', 'pip', 'install', '--upgrade', 'pip'])
            run([sys.executable, '-m', 'pip', 'install', '--only-binary=:all:',
                 '-r', str(PROJECT / 'requirements-build.txt')])
        run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'], timeout=900)
        # Reuse the supplied code-based logo; data/results are never embedded.
        if not (PROJECT / 'app_icon.ico').exists() or not (PROJECT / 'app_logo.png').exists():
            run([sys.executable, str(PROJECT / 'generate_logo.py')])
        if args.mode == 'managed':
            # Run the same complete source suite above, then the frozen self-test
            # in managed mode from the final ZIP. Do not start an ordinary
            # portable app and accidentally package its generated user data.
            executable = build('onedir', check=False)
            archive = create_managed_package(executable.parent)
            run([sys.executable, str(PROJECT / 'scripts' / 'check_managed_package.py'),
                 '--zip', str(archive), '--output', str(BUILD / 'managed-validation')], timeout=660)
            print(f'\nSUCCESS. Managed DEVELOPMENT package checked: {archive}', flush=True)
            print('Office deployment still requires approval under the existing application-control policy.')
            return 0
        modes = ('onedir', 'onefile') if args.mode == 'both' else (args.mode,)
        for mode in modes:
            executable = build(mode)
            print(f'Created and checked: {executable}', flush=True)
        if 'onedir' in modes:
            with zipfile.ZipFile(DIST / 'ApplianceSignalStudio_Portable.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
                folder = DIST / 'onedir' / 'ApplianceSignalStudio'
                for path in sorted(folder.rglob('*')):
                    if path.is_file():
                        archive.write(path, path.relative_to(folder.parent))
        print('\nSUCCESS. Keep the one-folder bundle intact when using the portable version.')
        return 0
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f'\nBUILD FAILED: {exc}', file=sys.stderr)
        if os.environ.get('GITHUB_ACTIONS')=='true' and (BUILD/'build.log').exists():
            tail=(BUILD/'build.log').read_text(encoding='utf-8',errors='replace')[-3000:]
            annotation=(str(exc)+'\n'+tail).replace('%','%25').replace('\r','%0D').replace('\n','%0A')
            print('::error title=Windows build diagnostics::'+annotation,flush=True)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
