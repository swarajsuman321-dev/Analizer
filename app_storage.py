"""Application data locations; never relocate executable code or change Windows policy.

The managed folder distribution defaults to AnalyzerData beside its executable.
Selection happens after Python loads and before the workbench/dependencies import.
Only Python's in-process temporary-data default and Matplotlib's data cache change;
the operating system's TEMP/TMP settings and DLL search paths remain untouched.
"""
import json
import os
from pathlib import Path
import sys
import tempfile

MANAGED_MARKER = 'managed-deployment.json'
MANAGED_IDENTITY = {'product': 'Appliance Signal Studio', 'schema': 1, 'mode': 'managed'}
_root = None
_managed = False
_initialized = False
_requested = False
_qt_application = None
_DIRECTORIES = {'settings': 'settings', 'output': 'output', 'logs': 'logs',
                'cache': 'cache', 'temp': 'Temp', 'updates': 'updates'}


def application_directory():
    return (Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False)
            else Path(__file__).resolve().parent)


def managed_mode():
    return _managed or os.environ.get('ANALIZER_MANAGED') == '1'


def data_directory():
    return _root


def storage_initialized():
    return _initialized


def storage_requested_early():
    """Read-only decision for the frozen Matplotlib runtime hook."""
    return (_requested or managed_mode() or bool(os.environ.get('ANALIZER_DATA_DIR'))
            or (application_directory() / MANAGED_MARKER).exists()
            or any(arg in ('--managed', '--choose-data-dir', '--data-dir')
                   or arg.startswith('--data-dir=') for arg in sys.argv[1:]))


def _check_managed_layout():
    if getattr(sys, 'frozen', False):
        runtime = Path(getattr(sys, '_MEIPASS', '')).resolve()
        expected = (application_directory() / '_internal').resolve()
        if runtime != expected:
            raise ValueError('Managed deployment requires the complete folder package. '
                             'Keep ApplianceSignalStudio.exe and _internal together. '
                             'Ask IT to approve that package; an extracted single EXE is not supported.')


def _managed_marker():
    marker = application_directory() / MANAGED_MARKER
    if not marker.exists():
        return False
    try:
        value = json.loads(marker.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValueError('Cannot read managed-deployment.json. Ask IT to restore the complete package.') from exc
    if value != MANAGED_IDENTITY:
        raise ValueError('Invalid managed-deployment.json. Ask IT to restore the complete package.')
    return True


def _validate_root(path):
    path = Path(path).expanduser()
    if not path.is_absolute():
        raise ValueError('Choose an absolute data folder path, including its drive or network location.')
    root = path.resolve(strict=False)
    app = application_directory()
    runtime = (app / '_internal').resolve(strict=False)
    # A dedicated data subdirectory beside the EXE is allowed. Never write data
    # directly into the program root, its parent, or its dependency directory.
    if root == app or app.is_relative_to(root) or root.is_relative_to(runtime):
        raise ValueError('Choose a dedicated data folder, such as AnalyzerData beside the EXE, '
                         'outside _internal and separate from the application files.')
    root.mkdir(parents=True, exist_ok=True)
    if not root.is_dir():
        raise ValueError('The chosen data location is not a folder.')
    for relative in ('settings', 'output', 'logs', 'cache', 'cache/matplotlib', 'Temp'):
        directory = root / relative
        if not directory.resolve(strict=False).is_relative_to(root):
            raise ValueError(f'The data subfolder points outside the chosen location: {directory}')
        directory.mkdir(parents=True, exist_ok=True)
        # Verify actual permissions; os.access does not establish Windows ACL access.
        with tempfile.TemporaryFile(dir=directory):
            pass
    return root


def data_subdirectory(name):
    if _root is None:
        raise RuntimeError('An Analyzer data folder has not been selected.')
    if name not in _DIRECTORIES:
        raise ValueError('Unknown Analyzer data category.')
    if name == 'updates' and managed_mode():
        raise PermissionError('Updates are deployed by your IT administrator in managed mode.')
    # Once selected, a missing/disconnected root must not be recreated or replaced
    # with a different location. The error is surfaced by the operation UI.
    if not _root.is_dir():
        raise OSError(f'The Analyzer data folder is unavailable: {_root}. Reconnect it or restart and choose an approved folder.')
    directory = _root / _DIRECTORIES[name]
    if not directory.resolve(strict=False).is_relative_to(_root):
        raise OSError(f'The data subfolder points outside the chosen location: {directory}')
    directory.mkdir(exist_ok=True)
    return directory


def _choose_directory(suggested, problem=''):
    # Retain QApplication until the workbench adopts it. This chooser does not
    # import the workbench, Matplotlib, plugins, or the updater.
    global _qt_application
    from PySide6 import QtWidgets
    _qt_application = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from app_storage_ui import choose_data_directory
    quit_on_close = _qt_application.quitOnLastWindowClosed()
    _qt_application.setQuitOnLastWindowClosed(False)
    try:
        return choose_data_directory(suggested, problem)
    finally:
        _qt_application.setQuitOnLastWindowClosed(quit_on_close)


def configure_storage(data_dir=None, *, managed=False, choose=False, interactive=True):
    """Return False on user cancellation; explicit/unattended failures never fall back."""
    global _root, _managed, _initialized, _requested
    if _initialized:
        return True
    # A marker cannot be negated by a command-line flag or environment override.
    marker_present = (application_directory() / MANAGED_MARKER).exists()
    _managed = bool(managed or managed_mode() or marker_present)
    _requested = bool(_managed or choose or data_dir is not None or os.environ.get('ANALIZER_DATA_DIR'))
    if marker_present:
        _managed_marker()
    if _managed:
        _check_managed_layout()
    selected = data_dir if data_dir is not None else os.environ.get('ANALIZER_DATA_DIR')
    if selected is None and _managed:
        selected = application_directory() / 'AnalyzerData'
    if selected is None and not choose:
        _initialized = True
        return True
    selected = selected if selected is not None else application_directory() / 'AnalyzerData'
    if choose:
        if not interactive:
            raise ValueError('Use --data-dir with an approved absolute folder for automated checks.')
        selected = _choose_directory(selected)
        if selected is None:
            return False
    while True:
        try:
            root = _validate_root(selected)
            break
        except (OSError, ValueError) as exc:
            if not interactive:
                raise
            selected = _choose_directory(selected, str(exc))
            if selected is None:
                return False
    _root = root
    # Set before importing plotting/analysis libraries. This is process-local
    # temporary DATA routing, not PyInstaller's DLL extraction location.
    tempfile.tempdir = str(root / 'Temp')
    os.environ['MPLCONFIGDIR'] = str(root / 'cache' / 'matplotlib')
    _initialized = True
    return True


def storage_diagnostics():
    root = data_directory()
    result = {'managed': managed_mode(), 'frozen': bool(getattr(sys, 'frozen', False)),
              'executable': str(Path(sys.executable).resolve()),
              'runtime_dir': str(Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent)).resolve()),
              'data_dir': str(root) if root is not None else '',
              'plugins_enabled': not managed_mode(), 'self_updates_enabled': not managed_mode()}
    if root is not None:
        result.update(settings_dir=str(root / 'settings'), output_dir=str(root / 'output'),
                      cache_dir=str(root / 'cache'), temp_dir=str(root / 'Temp'),
                      effective_temp_dir=str(Path(tempfile.gettempdir()).resolve()))
        matplotlib = sys.modules.get('matplotlib')
        if matplotlib is not None:
            result['matplotlib_cache_dir'] = str(Path(matplotlib.get_cachedir()).resolve())
    return result
