"""Portable outputs stay beside the EXE; installed outputs stay in Documents."""
from pathlib import Path
import os


def output_directory():
    override=os.environ.get('ANALIZER_OUTPUT_DIR')
    from app_storage import application_directory,documents_directory,first_writable_directory
    base=application_directory()
    from app_installation import installed_root
    if installed_root():
        base=documents_directory()
    preferred=Path(override).expanduser() if override else base/'SignalStudio_Output'
    candidates=[preferred] if override else [preferred,documents_directory()/'SignalStudio_Output']
    return first_writable_directory(candidates,'configured output' if override else 'output')


def output_path(name,category='reports'):
    if category not in ('reports','workspaces','templates','diagnostics','presets'):
        raise ValueError('Unknown output category')
    from app_lifecycle import settings_directory
    root=(settings_directory() if category in ('templates','presets') else output_directory())/category;root.mkdir(exist_ok=True)
    return root/Path(name).name
