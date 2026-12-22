"""Writable personal storage without assuming a drive or Windows user name."""
import os
from pathlib import Path
import sys
import tempfile
import threading

_settings_lock = threading.RLock()
_settings_choices = {}


def application_directory():
    return (Path(sys.executable) if getattr(sys, 'frozen', False)
            else Path(__file__)).resolve().parent


def documents_directory():
    """Honor Windows folder redirection, including OneDrive and network homes."""
    try:
        from PySide6.QtCore import QStandardPaths
        value = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        if value:
            return Path(value)
    except (ImportError, OSError, RuntimeError):
        pass
    return Path.home() / 'Documents'


def writable_directory(path):
    root = Path(path).expanduser()
    root.mkdir(parents=True, exist_ok=True)
    # An existing directory does not imply permission to create a file in it.
    with tempfile.TemporaryFile(dir=root):
        pass
    return root


def first_writable_directory(candidates, purpose):
    errors = []
    for candidate in dict.fromkeys(candidates):
        try:
            return writable_directory(candidate)
        except (OSError, ValueError) as exc:
            errors.append(f'{candidate}: {exc}')
    raise OSError(f'No writable {purpose} folder is available.\n' + '\n'.join(errors))


def default_settings_directory():
    roaming = os.environ.get('APPDATA')
    return (Path(roaming) if roaming else Path.home() / '.config') / 'ApplianceSignalStudio'


def settings_directory():
    override = os.environ.get('ANALIZER_SETTINGS_DIR') or os.environ.get('ANALIZER_OUTPUT_DIR')
    if override:
        # A configured destination must never be silently ignored.
        return first_writable_directory([Path(override).expanduser()], 'configured settings')
    candidates = []
    try:
        candidates.append(default_settings_directory())
    except (OSError, RuntimeError):
        pass
    from app_installation import installed_root
    if getattr(sys, 'frozen', False) and not installed_root():
        candidates.append(application_directory() / 'SignalStudio_Data')
    try:
        candidates.append(documents_directory() / 'ApplianceSignalStudio')
    except (OSError, RuntimeError):
        pass
    key = tuple(map(str, candidates))
    with _settings_lock:
        # Keep one settings identity throughout this process, even if another
        # location becomes writable while a recording is open. Environment
        # overrides and a different executable/profile still resolve afresh.
        if key not in _settings_choices:
            _settings_choices[key] = first_writable_directory(candidates, 'settings')
        root = _settings_choices[key]
        root.mkdir(parents=True, exist_ok=True)
        return root


def settings_location_notice(root):
    if not (os.environ.get('ANALIZER_SETTINGS_DIR') or os.environ.get('ANALIZER_OUTPUT_DIR')):
        try:
            alternate = root != default_settings_directory()
        except (OSError, RuntimeError):
            alternate = True
        if alternate:
            return f'The normal user settings folder is unavailable. Settings are stored in {root}. Previous files are kept.'
    return ''


def update_directory(kind):
    try:
        from PySide6.QtCore import QStandardPaths
        value = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
        if value:
            try:
                return writable_directory(Path(value) / 'updates' / kind)
            except (OSError, ValueError):
                pass
    except (ImportError, OSError, RuntimeError):
        pass
    return first_writable_directory([settings_directory() / 'updates' / kind], 'update')


def startup_log_directories():
    """Yield independent fallbacks; logging must also work without Qt/pandas."""
    local = os.environ.get('LOCALAPPDATA')
    if local:
        yield Path(local) / 'ApplianceSignalStudio'
    override = os.environ.get('ANALIZER_SETTINGS_DIR') or os.environ.get('ANALIZER_OUTPUT_DIR')
    if override:
        try:
            yield Path(override).expanduser() / 'diagnostics'
        except (OSError, RuntimeError):
            pass
    if getattr(sys, 'frozen', False):
        try:
            from app_installation import installed_root
            if not installed_root():
                yield application_directory() / 'SignalStudio_Data' / 'diagnostics'
        except (ImportError, OSError, ValueError, RuntimeError):
            pass
    try:
        yield documents_directory() / 'ApplianceSignalStudio' / 'diagnostics'
    except (OSError, RuntimeError):
        pass
    try:
        yield Path(tempfile.gettempdir()) / 'ApplianceSignalStudio' / 'diagnostics'
    except OSError:
        pass
