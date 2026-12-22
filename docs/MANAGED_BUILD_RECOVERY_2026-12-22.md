# Recovered standalone storage fix: 2.5.3 development

The published main branch remains 2.5.2. The existing open
[PR #4](https://github.com/swarajsuman321-dev/Analizer/pull/4) contains the managed
standalone implementation required for application data beside the executable.
It was recovered on 22 December 2026 rather than replacing it with a second
storage design.

## Download and use

[Download the tested GitHub artifact](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47989370972/artifacts/16136852997).
GitHub requires sign-in to download Actions artifacts. It is retained until
7 January 2027 at 05:01 UTC; this is a development artifact, not a public release.

1. Extract the downloaded artifact, then extract its
   `dist/ApplianceSignalStudio_Managed.zip` into a new application folder.
2. Keep the complete `ApplianceSignalStudio` folder together, including
   `ApplianceSignalStudio.exe`, `_internal` and `managed-deployment.json`.
3. Run that executable. Application data defaults to the adjacent `AnalyzerData`
   folder, including settings, output, logs, caches and Python temporary data.
4. If it cannot write there, choose a permitted data folder in the startup
   chooser. A custom choice must be selected again on later launches or supplied
   using `--data-dir` in a shortcut. No profile pointer is created.

Previous recordings, workspaces and settings are not moved or deleted. This
edition deliberately does not import another edition's settings or executable
plugins automatically. Open saved workspaces explicitly and retain the earlier
application/data copy while verifying the new deployment.

Managed mode disables plugins and in-app self-updates; IT deploys complete
reviewed updates. The bundled runtime stays in `_internal`, avoiding onefile
runtime extraction. System TEMP/TMP, DLL search paths and Windows security
settings remain unchanged. Windows/third-party components may still use the
system drive. An execution-policy block on the EXE or DLLs still needs the
organization's approval. See [the deployment guide](MANAGED_DEPLOYMENT.md).

## Verified source and evidence

The implementation was built from
`d2129e71447163c5ed406958bab319b6305e5923`. Its branch checkpoint `d872eaf`
only adds validation/progress documents; the application source is unchanged.

On 22 December, the GitHub API confirmed that managed run `47989370972`
completed successfully for that exact source and that artifact `16136852997`
is unexpired. Its recorded outer-artifact size of 155,259,049 bytes and SHA-256
`5fc104637d1cdc07e5ef502611866b0a0f105bd40a65423215abe1c236f23651`
match the permanent delivery record. The separate ordinary Windows run
`47989376215` is also now reported completed successfully.

The existing native report records **688 tests: 687 passed and one skipped**,
plus two successful real frozen managed self-tests using adjacent and custom
data roots. The inner managed ZIP is 156,315,861 bytes with SHA-256
`f1e1fdea197505e53444759be5675ee281054ee7db3b87c50d9eb45424d02034`.
Its previous independent byte/hash/CRC/layout verification remains in
[the delivery evidence](validation/managed-v2.5.3-delivery.json) and
[native evidence](validation/managed-v2.5.3-native.json).

The current Linux checkout reran all **20 storage, 14 managed-control and
14 managed-package tests**, all passing with Qt offscreen. No new binary was
built and those checks are not described as a fresh native Windows run.

The Cloud workspace could not mirror the artifact: its HTTPS proxy rejected the
artifact storage connection with `403 Forbidden`. No fresh ZIP byte/CRC
verification is claimed for this session. The GitHub artifact link above
provides the original tested package directly. No signed download URL or
credential is recorded here.

Next: test this managed package on the affected PC. If startup still fails,
retain the actual exception displayed by 2.5.3 or its
`AnalyzerData/logs/startup-error.log`. Unlike the old generic message, its
log-write failure path includes the original exception text. Main/public
publication and the affected PC's policy acceptance are not claimed complete.
