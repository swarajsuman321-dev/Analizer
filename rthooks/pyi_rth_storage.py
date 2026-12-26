"""Defer managed Matplotlib cache creation until the data folder is approved.

PyInstaller's standard hook unconditionally creates an OS temporary directory.
The spec substitutes this data-cache hook; DLL loading/extraction is unchanged.
Normal editions retain an isolated cache with PyInstaller's secure permissions.
"""
def _configure_cache():
    from app_storage import storage_requested_early
    if storage_requested_early():
        # windows_entry configures MPLCONFIGDIR before importing Matplotlib.
        # Do not create any cache until validation/interactive selection succeeds.
        return
    import atexit
    import os
    import shutil
    from _pyi_rth_utils.tempfile import secure_mkdtemp
    cache = secure_mkdtemp()
    os.environ['MPLCONFIGDIR'] = cache
    atexit.register(shutil.rmtree, cache, ignore_errors=True)


_configure_cache()
del _configure_cache
