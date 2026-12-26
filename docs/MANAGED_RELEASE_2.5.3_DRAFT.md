# Appliance Signal Studio 2.5.3 — Managed standalone

**Draft: trusted Windows code signing and final publication are pending.**
The attached candidate is the exact native-tested managed development ZIP.
It is not represented as signed. Its actual Windows signature status is in
`managed-candidate-v2.5.3.json`. The bundled guide retains its development-build
wording because the tested package bytes are preserved.

The user reports that this managed package opens on the affected PC. This
confirmation does not replace the organization's approval of the executable and
dependencies or establish that every corporate policy has been validated.

Download `ApplianceSignalStudio_Managed.zip` and extract the complete folder.
Keep the EXE, `_internal` and `managed-deployment.json` together. Application data
uses the adjacent `AnalyzerData` directory; an unwritable default offers an
explicit data-folder chooser. A custom folder can be supplied using `--data-dir`
in a shortcut to reuse it. The runtime is loaded from `_internal` rather than a
onefile temporary extraction directory. Original workspaces remain supported;
existing recordings and settings are not moved or deleted.

This edition disables executable plugins and in-app updates. IT deploys complete
reviewed packages. It does not change Windows security settings, system TEMP/TMP
or DLL search paths. Windows and third-party components can still use the system
drive.

Native source `d2129e71447163c5ed406958bab319b6305e5923` passed 688 Windows
tests (687 passed, one skipped) and two full frozen GUI self-tests, covering both
adjacent and custom data folders. All 48 storage/control/packaging source tests
were rerun successfully during recovery. Source values, CSV clocks, workspace
restoration and exports are included in the native checks. Native interactive
folder-picker testing and the other documented manual checks remain unperformed.

`managed-validation-v2.5.3.json` preserves the original native report.
`SHA256SUMS.txt` describes the staged candidate assets. After signing, the ZIP,
checksums and signature evidence must be regenerated and the actual signed
package checked before publication. A self-signed certificate must not be
presented as an organization-trusted publisher signature.

This managed-only tag keeps the ordinary 2.5.2 latest release and its three
update feeds intact. No publication command is included in the staging job.
