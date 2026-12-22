# Standalone folder and startup-error audit

Reviewed on 22 December 2026 against GitHub main
`1a8836ef7ce2fbc9fe4474e1569f55430b1ebbe7` (application 2.5.2).
The reviewed runtime/packaging files are unchanged from release source
`aab064ad337fdfe9fe4bd8fd34a3ee95f314cbc9`.

## Findings

The application bundles its Python/Qt runtime and supports standalone EXE and
standalone folder distributions. Runtime paths reviewed here do not require a
particular Windows username or a hardcoded `C:\Users` location. They follow
the running executable, Windows environment values or a Qt known folder.
A relocated or hidden user profile is not itself evidence of a startup defect.

Standalone packaging still uses personal storage; it does not keep all data
inside the executable's folder.

| Item | Current implementation |
| --- | --- |
| Single-file runtime | `ApplianceSignalStudio.spec` builds PyInstaller onefile without a `runtime_tmpdir` override; normal bootloader temporary extraction applies. |
| Standalone folder | The complete EXE and `_internal` folder stay together; this avoids onefile runtime extraction. Other operations can still use temporary files. |
| Settings, templates and presets | `app_lifecycle.settings_directory()` defaults to `%APPDATA%\ApplianceSignalStudio`; `ANALIZER_SETTINGS_DIR`, then the legacy `ANALIZER_OUTPUT_DIR` override take precedence. |
| Standalone reports and workspaces | `app_output.output_directory()` defaults to `SignalStudio_Output` beside the running EXE. An explicit `ANALIZER_OUTPUT_DIR` overrides it. |
| Read-only standalone output fallback | `Path.home()/Documents/SignalStudio_Output`; this branch does not query the redirected Windows Documents known folder. |
| Installed output | Qt's Windows Documents known folder, with a home/Documents fallback when Qt returns no folder. |
| Update cache/recovery | `app_info.InfoTab.update_directory()` uses Qt `AppLocalDataLocation/updates/<edition>`; the settings/output overrides do not relocate it. |
| Startup error log | `windows_entry.startup_error()` uses `%LOCALAPPDATA%\ApplianceSignalStudio\startup-error.log`, or a home-based directory when LOCALAPPDATA is absent. |
| Simulation ZIP staging | `app_simulation_package.py` uses Python's normal temporary directory. |

The EXE specification does not request elevation. The separate Setup package
uses `PrivilegesRequired=lowest` and a per-user `{localappdata}` default.
These choices do not establish permission under a particular organization's
application-control policy.

## Meaning of the reported message

The exact message

> The analyzer could not start. Run the diagnostic build for details.

is emitted by the `except OSError` branch in `windows_entry.startup_error()`.
The application has already reached Python, caught an original startup
exception, and then failed to create or write its normal startup log. The branch
discards the original exception from the visible message.

This confirms a log-write failure. It does not identify the original startup
exception or prove an administrator blocked process execution. Permissions,
an unavailable/invalid location and other filesystem errors need distinguishing.
The colleague's running version and distribution are not confirmed by this
message alone.

There is also a confirmed source-level limitation: `run_workbench()` calls
`prepare_user_data()` before constructing its main window. Failure to create the
settings directory propagates out of startup. A denied settings directory can
therefore prevent even a standalone copy from opening. This was reproduced with
an injected write denial, not on the colleague's computer.

## Verification and next diagnostic

Eight Linux source probes passed with synthetic relocated profiles, mocked
frozen-runtime identity and injected filesystem failures. They verified dynamic
APPDATA selection, settings/output override precedence, output placement beside
the EXE, the literal home/Documents fallback, propagation of a settings denial,
normal log contents and exact reproduction of the reported fallback message.
Windows MessageBox was mocked. No private recordings or personal machine paths
were used. This is not native Windows execution or a corporate-policy test.

The existing executable has a diagnostic entry point. From a writable folder
containing the complete application, run in PowerShell:

```powershell
.\ApplianceSignalStudio.exe --installation-check --report ".\startup-check.json"
```

Read `startup-check.json` after the check finishes. It checks the bundled runtime
without opening or rewriting personal settings. A successful result does not
verify normal settings/output access; a failed result records the dependency or
runtime exception. Review any machine paths in a report before sharing it, and
keep raw support reports out of the public repository.

Next: obtain the actual native report and edition/version, then isolate settings
and output access using the existing per-process overrides if the runtime check
passes. A future diagnostic improvement should preserve the original startup
exception when log writing fails. A folder-portable mode would also need to
address update storage and temporary-file behavior explicitly.

This audit changes documentation only. It does not alter application defaults,
claim to repair the colleague's machine or publish a new executable.
