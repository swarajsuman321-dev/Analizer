# Managed Analyzer development package

`ApplianceSignalStudio_Managed.zip` is a development package for user and IT
testing. It is a genuine one-folder PyInstaller distribution of Appliance Signal
Studio. Keep the complete `ApplianceSignalStudio` folder together: the executable
loads its Python runtime and native libraries from the adjacent `_internal`
directory. It does not use a single-file executable that extracts those runtime
files into a randomly named `_MEI` folder.

The package includes `managed-deployment.json` next to the executable. Its exact
supported contents are:

```json
{"product": "Appliance Signal Studio", "schema": 1, "mode": "managed"}
```

The marker selects managed application behavior. It does not grant permission to
execute under Windows application-control policy. Do not remove or edit it to
change the behavior of this deployment.

## Normal use

1. Ask IT to approve and deploy the complete package in an appropriate location.
   This can be on the system drive or another drive; the drive letter does not
   establish approval.
2. Open `ApplianceSignalStudio.exe` from the complete extracted folder.
3. The managed edition uses `AnalyzerData` beside the executable for its mutable
   application data. Its application-controlled temporary data uses the `Temp`
   subfolder within that data folder.
4. If that data location cannot be written, the interactive application explains
   the problem and offers a folder chooser. Select a data folder approved for
   your work. There is no silent fallback to a different location on C:.

An example layout is:

| Item | Purpose |
| --- | --- |
| `ApplianceSignalStudio.exe` | Application executable |
| `_internal` | Bundled Python runtime, native libraries, and application resources |
| `managed-deployment.json` | Managed-edition configuration marker |
| `AnalyzerData` | Application settings, analysis output, and caches |
| `AnalyzerData/Temp` | Application-controlled temporary data |

The selected data folder is separate from `_internal`; the application does not
copy executable runtime files or install executable plugins into it. Existing
recordings are read from the files you open; they are not moved into the
application installation by choosing a data directory.

## Explicit data folder and folder chooser

IT may provide a shortcut with an approved absolute data directory:

```text
"<approved application folder>\ApplianceSignalStudio.exe" --data-dir "<approved absolute data folder>"
```

To choose the data folder interactively for this launch:

```text
"<approved application folder>\ApplianceSignalStudio.exe" --choose-data-dir
```

`--managed` is also supported for an explicitly managed launch; this package's
adjacent marker enables managed mode automatically. A chosen custom directory is
not recorded as a hidden pointer in the user's C: profile. Supply `--data-dir` in
the shortcut to reuse the choice on future launches. Without an explicit choice,
the managed package starts with its adjacent `AnalyzerData` location again.

Native automated checks should pass `--data-dir` when using a protected
installation directory so that they do not wait for an interactive chooser. The
packaging check deliberately tests both a writable adjacent default and an
explicit custom data directory, including a path containing spaces.

## Application policy and installation permissions

The original error, “This program is blocked by group policy,” occurs while
Windows loads the Python runtime. The application has not yet reached its GUI.
An in-app data-folder picker cannot resolve a policy block at that earlier
stage. The revised package removes one-file runtime extraction, but successful
startup still requires permission for the executable and relevant dependencies.
IT should inspect the applicable Windows application-control events and approve
the actual package under its normal process.

Keep runtime files protected from ordinary modification. IT can provision write
access to `AnalyzerData` specifically, or supply a separate approved data folder;
do not make the entire runtime directory writable just to enable data storage.
If IT uses path-based application allowances, a writable `AnalyzerData` subtree
must not become a place where arbitrary executable files are permitted. Use the
organization's appropriate publisher/hash rules or restrict the data subtree.

The managed edition disables executable plugins and application self-updates.
IT deploys complete reviewed updates while retaining the chosen user data. The
application does not disable security controls, alter policy, or change the
system `TEMP` or `TMP` environment variables. Choosing another drive is not an
application-control bypass and is not a substitute for approval.

The managed-aware Matplotlib packaging hook selects the application's data cache
before the main window opens. A policy-approved runtime must still load first.
This package does not claim that Windows, graphics drivers, or every third-party
component will make no use of the system drive. The supported promise concerns
the application's selected data locations and its bundled runtime location.

## Build and validation

On a Windows development machine with the reviewed 64-bit Python build setup:

```text
build_windows.bat --mode managed
```

Or, from an already prepared build environment:

```text
.venv-exe\Scripts\python.exe build_exe.py --mode managed --skip-install
```

The build runs the existing complete source unit-test suite, creates a genuine
one-folder runtime, then creates `dist/ApplianceSignalStudio_Managed.zip` without
modifying the ordinary portable distribution. The managed ZIP is extracted and
the real frozen application's complete self-test is run twice: once with its
adjacent data default and once with an explicit separate data folder. Validation
requires the expected runtime/data paths, managed restrictions, GUI self-test,
and unchanged packaged runtime files. It verifies Python's effective temporary
directory and Matplotlib's actual cache directory, then reads the font cache
generated by rendering to confirm that cache content reached the selected
folder. The second launch must leave the first launch's adjacent data files
unchanged. A data-directory scan rejects executable payloads left by those
checks. Archive contents, CRC, SHA-256, and generated font-cache evidence are also
recorded.

Results are written to `build/managed-validation/managed-validation.json` with
per-invocation reports and bounded process diagnostics. A failed gate is a failed
development build. The dedicated GitHub workflow uploads artifacts labelled
`MANAGED-DEVELOPMENT`; it does not publish a release or replace the immutable
2.5.2 release assets. The existing full Windows release workflow remains intact.

This focused workflow does not run the ordinary installer lifecycle, all three
distribution acceptance runs, or the real self-updater transaction. Its native
checks do not establish compatibility with the affected office-PC policy, and
they do not automate clicking the interactive folder chooser. Record those
remaining checks explicitly before a managed deployment is approved.

## Technical references

- [PyInstaller operating modes](https://pyinstaller.org/en/stable/operating-mode.html)
- [PyInstaller runtime paths](https://pyinstaller.org/en/stable/runtime-information.html)
- [Microsoft application-control event diagnostics](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/operations/event-id-explanations)
- [Microsoft AppLocker rules and writable path considerations](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/applocker/working-with-applocker-rules)
- [Microsoft guidance on application and user-data locations](https://learn.microsoft.com/en-us/windows/desktop/shell/sec-shell)
