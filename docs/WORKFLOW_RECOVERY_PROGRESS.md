# Analysis workflow recovery

Published release: **2.5.2**, independently verified on 3 December 2026.
Current release branch: `release/2.5.2`; recovered development branch:
`feature/recover-analysis-workflow`.

## 26 December 2026: latest-version publication requested again

After the unsigned signature result and signing dependency were explained, the
user again asks to release the latest version. Proceed with the release task,
explicitly marking Windows publisher signing **UNSIGNED**; signing is a separate
remaining dependency, not a signed-build claim. Do not replace published bytes
later to add a signature under the same version.

Dedicated branch `release/2.5.3-publish-2026-12-26` promotes both existing
successful native runs from the exact tested source `d2129e7`. It publishes
ordinary Setup/EXE/folder ZIP plus the exact managed ZIP the user tested,
matching updater feeds, manual, deployment guide, combined native evidence,
actual Windows signature report and SHA256SUMS. Original runtime bytes are
preserved, and upload hashes are verified before final/latest publication.
All three new promotion tests and seven staging tests passed locally. See
[the release promotion record](RELEASE_2.5.3.md). Publication is not yet claimed;
the native publication job, public assets/feeds and source merge must be checked.

## 26 December 2026: user-confirmed startup and signed-release preparation

The user confirms that the managed app opens on the affected PC and requests
Windows signing and release. Treat this as a user startup confirmation, not a
complete corporate-policy certification or completion of all manual checks.

Prepared the managed-only `managed-v2.5.3` draft-release job on dedicated branch
`release/managed-2.5.3-2026-12-22`. It retrieves the immutable native-tested
artifact on a Windows runner, verifies source/run identity, outer and inner
hashes, archive layout and original native-report identity, then uses Windows
Authenticode inspection on the exact bundled EXE. It stages the unchanged ZIP,
manual, guide, native evidence, signature/provenance report and checksums in a
draft. It has no public-publish command, does not overwrite different existing
assets, and does not alter the ordinary latest release/update feeds.

All seven candidate-provenance/publication-boundary tests passed locally. The
original application/runtime source is unchanged from native-tested `d2129e7`.
No trusted signature or public release is claimed. Existing workflows have no
code-signing step; the connector's attempt to list repository secret names was
denied with 403, so certificate availability is unknown. A question about the
company signing service/certificate configuration is pending. Private keys and
passwords must be supplied through appropriate service/repository settings,
never chat or committed files. The staging job does not invent a publisher or
use a self-signed certificate as trusted signing.

The native staging job [51949493299](https://github.com/swarajsuman321-dev/Analizer/actions/runs/51949493299)
completed successfully on 26 December. All seven staging tests passed on Windows.
It verified the original artifact and ZIP, then staged six files in the
[managed draft](https://github.com/swarajsuman321-dev/Analizer/releases/tag/untagged-1ffb44528a50698a0188)
(release ID `498403598`, target `d2129e7`). API verification confirms the draft
state and the ZIP's original 156,315,861-byte size and SHA-256. Windows reported
the bundled EXE as **NotSigned**, with no signer or timestamp certificate. The
actual report is preserved in
[candidate-signature evidence](validation/managed-v2.5.3-candidate-signature.json).
The public latest-release API still returns final `v2.5.2`.

Next: obtain the authorized signing method and publisher identity, sign through
that provider, rerun checks on the actual signed ZIP and regenerate its
hashes/evidence before final publication. The user-authorized release remains
pending that signing dependency. Do not merge the ordinary release branch or
publish unsigned assets as though signed. No private key/password was requested
in chat, read from repository secrets or committed.

## 22 December 2026: recovered the managed standalone fix for delivery

The user asked to fix the startup/user-folder failure after the main-branch
audit. Repository-wide build history revealed that the existing managed 2.5.3
implementation on `fix/managed-portable-storage-2026-12-08` already provides
explicit application-local data storage, a denied-folder chooser and visible
startup exception details. Preserve that implementation and its existing PR #4;
do not replace it with an independent automatic-fallback storage prototype.

Recovery uses checkpoint `d872eaf`, whose application source is identical to the
native-tested `d2129e7`; only evidence/progress documents differ. GitHub confirmed
managed Windows run `47989370972` succeeded and artifact `16136852997` is still
available until 7 January 2027. Its current size/digest match the saved delivery
record. The separate ordinary Windows run `47989376215` also now reports success.
This session reran 20 storage, 14 managed-control and 14 managed-package source
tests with Qt offscreen: all 48 passed.

The Cloud proxy rejected the artifact-storage HTTPS tunnel with 403, preventing
a fresh local copy or new byte/CRC check. The original native-tested artifact is
available through its GitHub download link. Detailed instructions, limits and
evidence are in [the recovery record](MANAGED_BUILD_RECOVERY_2026-12-22.md).
No new executable, main merge or public release is claimed by this checkpoint.

Next concrete task: run the recovered managed package on the affected PC, using
its complete folder and adjacent AnalyzerData or a deliberately selected data
folder. Capture the actual 2.5.3 exception/log if it still fails. Company policy
acceptance and native interactive folder-picker validation remain unperformed.

## 8 December 2026: managed portable data folders (development)

The user reports a Python DLL blocked by office group policy, including when
using what they call the portable app. They explicitly require a safe solution
without bypassing security and asked for a folder beside the application for
temporary activity. Work is on `fix/managed-portable-storage-2026-12-08`.

Development version **2.5.3** adds a separate genuine one-folder managed package.
The package keeps runtime files in `_internal`; its marker defaults application data to
`AnalyzerData` beside the EXE, and routes Python temporary data to its `Temp`
subfolder, with distinct cache/settings/output/log folders. A denied default
offers an explicit approved-folder chooser; `--data-dir` and
`--choose-data-dir` support managed shortcuts and deliberate selection. No
profile pointer or silent storage fallback is created. Missing selected roots
produce errors. The frozen Matplotlib cache hook defers to validated storage
before creating its data cache. System TEMP/TMP and DLL search/extraction
locations are unchanged. Windows/native libraries can still use the system
drive; a folder chooser cannot execute before Python is permitted to load.

Managed mode blocks executable plugins and all in-app update network/import/
staging/launch paths before their side effects. Other editions no longer request
a PowerShell execution-policy override. Their update helper must acknowledge
readiness before the current app closes; a rejected or cancelled startup keeps
the app running. Custom storage propagates to normal update restarts. Explicit
data roots do not automatically import another edition's settings/plugins or
write installation registry records. Existing source data and releases remain.

Local validation: **20 storage**, **14 managed controls**, **14 managed packaging**,
and **4 manual/UI** tests passed. Existing update/installer/dual-distribution
suites passed **32 tests with two native-Windows skips**. A real offscreen
chooser accepted a Unicode path, handed over to a live Qt window and cancelled
cleanly. The complete source application self-test passed in managed mode,
including four fresh CSV clock formats, save/restore, exports and plugin
rejection. These are source checks, not a Windows executable certification.

Native managed Windows validation **passed** for source
`d2129e71447163c5ed406958bab319b6305e5923` in
[run 47989370972](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47989370972).
The complete native source suite ran **688 tests in 517.838 seconds: 687 passed,
one skipped, no failures or errors**. The final ZIP passed two complete frozen
application self-tests: adjacent `AnalyzerData` and an explicit `Selected Data`
folder. Both loaded the runtime from the package's `_internal` directory and
reported Python's actual temporary directory as the selected root's `Temp`.
Matplotlib's actual cache was `cache/matplotlib` inside each selected data root;
each run generated a readable font cache containing 184 fonts. Runtime payload
hashes remained unchanged, and the second launch left the first data folder's
existing files unchanged. Both GUI self-tests passed the four CSV timing formats,
workspace recovery, source preservation, exports and managed plugin rejection.

The checked managed ZIP has **2,599 files**, is **156,315,861 bytes**, and has
SHA-256 `f1e1fdea197505e53444759be5675ee281054ee7db3b87c50d9eb45424d02034`.
Independent download verification matched the outer GitHub artifact's size/hash
and the inner ZIP's native-report size/hash, checked CRC and layout, verified
the EXE/Python DLL digests and matched packaged instructions to the source.
The exact ZIP is prepared as `ApplianceSignalStudio_Managed_2.5.3_Development.zip`
for direct user download. Permanent evidence is in
`docs/validation/managed-v2.5.3-native.json` and
`docs/validation/managed-v2.5.3-delivery.json`.

This remains a **development** package on draft PR #4. Main and the public
v2.5.2 release are unchanged. As of 8 December 2026 at 05:05 UTC, the separate
ordinary Windows [run 47989376215](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47989376215)
had passed its initial native update/channel checks and was still building and
testing its ordinary editions; the full ordinary installer/update lifecycle is
not yet claimed revalidated. Office-PC policy acceptance and a native interactive
folder-picker test remain unperformed. Windows and third-party components may
still use the system drive. The next deployment check is to have the actual
office policy approve the EXE/dependencies and test the managed package on that
laptop. See `docs/MANAGED_DEPLOYMENT.md`.

The first native managed run `47987778478` stopped before packaging: **688 tests
in 509.357 seconds, 13 failures and one skip**. All failures were in new storage
or package tests. Windows supplied 8.3 fixture paths (`RUNNER~1`) while product
paths were canonical, and Windows normalized a deliberately malformed ZIP test
entry before it reached validation. Fixture roots now use canonical paths while
retaining all boundary/no-fallback assertions. The archive gate examines the
original ZIP spelling, and its test deliberately preserves malformed spelling.
The corrected **20 storage and 14 package tests passed locally**. No native
package was produced by that failed run. The subsequent successful native gate
and its exact downloadable package are recorded above.

## 3 December 2026: 2.5.2 released and independently verified

The user explicitly requested publication after receiving the verified timing
fix. PR #3 was squash-merged to main as
`aab064ad337fdfe9fe4bd8fd34a3ee95f314cbc9`.
[Windows release run 47067501117](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47067501117)
completed successfully and published the immutable
[v2.5.2 release](https://github.com/swarajsuman321-dev/Analizer/releases/tag/v2.5.2)
as the latest version. The public tag resolves to that exact tested source.

The final native suite ran **640 tests in 466.553 seconds: 639 passed, one skipped,
zero expected failures and no failures or errors**. All three frozen GUI smoke
reports passed all four synthetic clock formats through fresh Open, Save,
new-session Restore and another fresh Open, including source preservation.
Installer lifecycle passed **7 checks**; packaged recording acceptance passed
**53/53 in each of three editions**, with zero runner/callback errors; actual
application updates and workspace recovery passed **13 checks**. Five manual
platform checks remain explicitly unrun in the evidence.

Independent public verification downloaded all three binaries and matched their
sizes and SHA-256 hashes against the native report, matching update manifests and
GitHub asset metadata. For each edition, its latest and versioned feeds agree;
all six manifest responses identify 2.5.2. The complete portable ZIP passed CRC and required-runtime
inventory checks. The published manual matches the bundled manual byte-for-byte
and the exact source manual after line-ending normalization. Published release
notes also match the source generator. All eight public release assets were
verified, and GitHub confirms v2.5.2 is public, final and latest.

Permanent native/public evidence is in `docs/validation/release-v2.5.2.json`;
download links, behavior and limitations are in `docs/RELEASE_2.5.2.md` and the
README. Final verification updates documentation only; released binaries and the
immutable release source are unchanged. Fresh release preparation had also
passed seven release/evidence regressions and four manual/UI checks.

Use the official 2.5.2 downloads or matching application update feed. Open the
original recording fresh to apply corrected clock detection; restoring an old
workspace retains the coordinates saved in that workspace.

## 3 December 2026: development timing correction before publication

The user reported that only the analysis restored after an update worked, while
opening a recording fresh in 2.5.1 did not, and authorized fixing the tool on
GitHub. Work is on `fix/timestamp-import-2026-12-03` and
[PR #3](https://github.com/swarajsuman321-dev/Analizer/pull/3).

The native **2.5.2 development build was verified** and made available from
[the Windows artifact](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47049980718/artifacts/15694653296).
At that earlier checkpoint, the public release and update feed remained
2.5.1; the main merge and publication recorded above had not yet occurred.
Public regression fixtures and evidence use synthetic data or the repository's
previously approved recording fixtures.

### Cause and correction

The automatic importer recognized its existing English clock labels but missed
the exact Chinese time heading `时间`, including a BOM-prefixed form. Synthetic
reproductions showed that this falls back to sample numbers. Workspace restore
loads saved coordinate arrays without detecting the CSV clock again, explaining
why restore and fresh Open can behave differently.

The shared matcher now recognizes normalized exact `时间` as time. It retains
original source keys and text; longer headings describing remaining time do not
become clocks. Related synthetic regressions also cover:

- Encoding markers and surrounding whitespace on separate Date/Time headings.
- Numeric YYYYMMDD calendar dates paired with fractional clock text.
- Malformed compact-date cells, including short numbers that pandas can
  otherwise interpret as different valid calendar dates.
- Sparse numeric clocks with an explicit unit and a nonzero starting coordinate.
- Known simulator time headings that must retain their existing minute unit.
- Explicit original column key `0`, stable duplicate ordering and original rows.

`ingest_table` reprojects a retained source table without rereading its file. It
records automatic, explicit-column or sample selection. Ordinary Open reviews
only new automatic sample fallbacks: choose the recorded clock and unit, or
explicitly Keep sample numbers. Choices are collected before a background worker
builds the complete staged result; cancellation leaves the live workspace
unchanged. Recognized clocks, TDMS, deliberate sample imports and workspace
restoration retain their existing paths. No sampling frequency is guessed.

### Source and packaged regression coverage

The shared workbench smoke now runs four synthetic formats:

1. BOM-prefixed combined datetime.
2. Padded/BOM separate Date and Time.
3. Numeric YYYYMMDD with clock text.
4. Exact `时间`, including duplicate times, unequal fractional intervals and a gap.

Each format runs the real Open handler, Save, Restore in a new window with
separate empty settings, and another fresh Open. Original source bytes/text,
minute coordinates and plot labels are checked. Each fixture has six rows and
two signals. The first three span 0.50075 seconds; the Chinese fixture spans
120.201123 seconds. These are deliberately synthetic values, not statistics
published from a private recording.

Focused validation passed all 16 CSV parser tests and all 12 coordinate-review
GUI tests. The complete Linux source suite passed **640 tests in 488.043 seconds:
635 passed, five native-Windows-only skips, no failures or expected failures**.
The complete source application self-test also passed.

### Published 2.5.1 diagnostic

The unchanged published standalone EXE was independently downloaded and checked:
155,398,884 bytes, SHA-256
`1bf61dacd1fdd270d39f29f362a03a0d315ba29e17341f01e99200d26615007d`.
The updater references the same asset. Its extracted importer/workbench bytecode
matches the original 2.5.1 source after excluding build-path metadata.

[Native diagnostic run 47046157463](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47046157463)
passed a separate synthetic English-heading fixture through actual Windows
file dialogs, save/restore and fresh reopen with isolated settings. That fixture
has six rows, two signals and a 0.5005-second span. It did not cover the Chinese
heading and is not a complete 2.5.0-to-2.5.1 updater transaction. See
`docs/validation/csv-fresh-download-2026-12-03.json`.

### Native build investigation and final result

The first native run
[47048458019](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47048458019)
passed the new import regressions but exited with Windows access violation
3221225477 before packaging. The fault-enabled
[rerun 47049321585](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47049321585)
located the crash in `ThemeController.apply` at global stylesheet application
while constructing the next window in test setup.

A bounded investigation found standalone coordinate dialogs pending deferred
deletion in the manual test event loop. Their teardown now drains DeferredDelete
and asserts that no coordinate dialog survives. The 12 coordinate tests and the
two adjacent desktop-restore tests pass together. No speculative product
stylesheet or lifetime change was made.

The cleanup-only
[Windows run 47049980718](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47049980718)
completed successfully:

- **640 native tests in 499.379 seconds: 639 passed, one skipped, zero expected
  failures.**
- Fresh folder-based and standalone EXE builds, plus standalone restart smoke,
  each verified all four clock formats and source preservation.
- **7 installer lifecycle checks passed.**
- **53/53 packaged recording checks passed in each of the standalone EXE,
  standalone folder and installed editions**, with zero runner/callback errors.
- **13 actual application update/workspace-recovery checks passed.**
- Five manual platform checks remain explicitly unrun in the evidence;
  automated results do not replace physical mixed-monitor/accessibility or
  prolonged-workload checks.

The unchanged native report is preserved in
`docs/validation/build-v2.5.2-csv-import.json`. Its source commit
`7aac0a44535f5ed098496caf81bd812a7d6e19d3` is GitHub's PR merge checkout. GitHub's
Git API confirms that it and tested branch head
`c219b4cb200fbe4f168f5018a746ba0dd83d01c3` have the identical tree
`9c217e67dd4d0c20faf03c9e05c3651c9b0bd8d2`.

Downloaded artifact `15694653296` (444,475,848 bytes) matches its GitHub SHA-256
`92e140cc4326f905699d3200a772835174c9bf4d04086484bd53c8b6d2ef9d7c`.
The extracted standalone EXE matches the exact tested binary in native evidence:
155,407,847 bytes, SHA-256
`1a449e4ce34c3c90f9a3c485b1165344085b4cd690c7d45b3fa276ba4e0710e5`.
The artifact expires on 2 January 2027 under GitHub's 30-day build retention.

### Continuation at the development checkpoint

At that checkpoint, the next task was review of PR #3 and publication through
the existing gated main-branch workflow. The final evidence checkpoint updates documentation and changes
regression fixture calendar origins and spans to independently chosen synthetic data.
All 16 CSV parser tests passed again after that fixture-only change. Application
code is unchanged from the validated build. The checkpoint's CI-skip marker must
not be copied into a release/squash commit. That earlier delivery did not claim a public
2.5.2 release or main merge.

Do not silently rewrite restored sample coordinates: deliberate sample imports
and failed legacy clock detection cannot be distinguished in old workspaces.
For manual coordinate selection, the existing Tools → Data → Import with
coordinate settings route remains available. Choose the recorded source column
and its actual unit; timestamp text can use Auto.

## Previous release: 2.5.1 published; corporate export delivery validated

The new cloud workspace is connected. The user explicitly requested publication
of the CSV/panning fix before a source ZIP and corporate upload guide. The tested
correction was recovered from `fix/aligned-graph-panning`; unrelated archived and
older development branches remain separate and will be retained in the history
backup rather than merged into current application code.

Release source `4300b79a9fbca8754e3f1b328b1dff703ddb4e78` passed
[Windows run 41433633248](https://github.com/swarajsuman321-dev/Analizer/actions/runs/41433633248)
in **41m 52s** and published immutable v2.5.1. Actual native discovery ran
**617 tests: 616 passed, 1 skip, zero expected failures**. All 53 recording checks
passed in each package form, installer lifecycle passed 7 checks and actual
application update/recovery passed 13 checks. Fresh local preparation also passed
42 focused checks, the 2.5.1 source self-test and pip dependency consistency.

All three public binaries were downloaded and their sizes/hashes matched native
evidence and manifests. Latest/versioned feeds agree; ZIP CRC/inventory, the
public tag and the published/bundled/source manual were independently checked.
See `docs/validation/release-v2.5.1.json` and `docs/RELEASE_2.5.1.md`.
The five manual Windows platform checks remain unrun and disclosed.

Publication is now guarded to the original GitHub.com repository, so a corporate
copy does not automatically publish with the old release configuration. Current
app update feeds still use GitHub.com. Corporate configuration/authentication
stays on the user's work computer; no direct corporate push has been performed.

Final delivery exports are prepared outside Git: clean tracked-source ZIP,
size/count-bounded browser-upload batches, a complete branches/tags/history bundle,
checksums and a corporate guide. Their generated migration manifest records the
actual source/ref snapshot and archive/restore verification. Private CSV uploads,
local environments, credentials and generated measurement reports are excluded.
Export verification passed for all 321 tracked source files: complete ZIP CRC,
five browser batches matching every source byte, and an offline history-bundle
restore retaining all 8 server branches and 17 tags. Each browser batch has at
most 90 files and 20 MiB of raw source. Final package hashes and exact ref snapshots
are delivered in `MIGRATION_MANIFEST.json` and `SHA256SUMS.txt`, outside the public
repository. The corporate server has not been accessed or modified by this agent.

## Validated CSV clock and aligned-panning correction

The user supplied a CSV after showing 2.5.0 plots labelled sample (ksample),
with independently moving X views and A/B cursors. Work is on
`fix/aligned-graph-panning`; published 2.5.0 remains immutable.

- Exact-file reproduction confirmed the ordinary CSV reader retains an invisible
  UTF-8 BOM before the datetime heading. The released clock-name matcher misses
  that heading, so affected signals incorrectly use sample coordinates.
- The CSV clock-heading matcher now ignores the BOM and surrounding whitespace
  while retaining original source keys and text. The user confirmed other files
  already import correctly, so the fix retains the existing clock-selection and
  parsing rules rather than extending them to new heading/value heuristics.
  Corrected imports use the recorded timestamps on a minute axis, preserving
  milliseconds and original source text.
- Same-recording sample graphs now share X ranges, A/B positions, hover/readout
  and fit bounds. Real horizontal drags from either pane move its aligned group
  with the general time lock off; unrelated sample recordings and frequency
  results remain independent. Pan does not move A/B or change stored samples.
- Source `cfaaf9c92e294f7b14e432e0d1a7647232996849` passed complete discovery:
  **617 tests in 328.478 seconds, 612 passed, 5 platform skips, zero failures or
  errors**. All 102 focused checks passed, and the source workbench self-test
  passed. Exact-file GUI acceptance passed all nine checks with zero callback
  errors, including real horizontal drags from either graph, shared A/B, all
  readout rows and unchanged source arrays/table/file. Private CSV data
  stays outside Git; the BOM fixture uses synthetic timestamps and values.
- A compatible CSV copy removes only the three-byte BOM and preserves every
  subsequent byte. It was verified using the released 2.5.0 importer with minute
  coordinates. The private copy is in the workspace output directory, not Git.
  Reopen it as a new recording;
  restoring an old sample-indexed workspace does not reimport its clock.
- Local evidence is retained in
  `docs/validation/csv-clock-aligned-panning-local.json`. Native Windows validation
  and a new installer/release had not been run at that local checkpoint; v2.5.1
  now completes those native gates as recorded above.

The file establishes recording time, not a verified program-start event. Program
time zero still needs the confirmed start point; no start is inferred from the
filename or signal activity. The correction is now included in the published
2.5.1 Windows packages.

## Published 2.5.0 release checkpoint

The user explicitly authorized release on 31 October 2026. Release preparation
updates the current manual/release summary and download documentation without
changing the validated application behavior. All 7 release/evidence checks and
4 manual/UI checks passed. Only the 2.5.0 version manual was regenerated;
historical manuals are unchanged. Main was fast-forwarded to release source
`da8766f2c60c235c1af1ee2a9e3ddcc3a8a41dfb` and pushed. The
[release workflow 41186819267](https://github.com/swarajsuman321-dev/Analizer/actions/runs/41186819267)
finished with **Success in 40m 25s** and published the immutable
[v2.5.0 release](https://github.com/swarajsuman321-dev/Analizer/releases/tag/v2.5.0).
Native discovery ran **609 tests: 608 passed, 1 platform skip, zero expected
failures**. All **53 recording checks passed in each of the three package forms**;
the installer lifecycle passed 7 checks and actual application update/recovery
passed 13 checks.

All three public binaries were downloaded and their sizes/SHA-256 hashes matched
the native evidence and update manifests. Latest and immutable versioned feeds
agree for all editions. The public ZIP passed CRC/inventory checks; its bundled
2.5.0 manual matches the published manual byte-for-byte, and source content
matches after line-ending normalization. The public release tag resolves to the
exact tested source above. Permanent native/public evidence is committed in
`docs/validation/release-v2.5.0.json`; package links and limitations are in
`docs/RELEASE_2.5.0.md`. Windows binaries were not manually executed in this Linux
environment. The five physical Windows checks remain unrun and disclosed.
The broader comparison architecture remains deferred roadmap work; no additional
features are being started as part of publication.

## Validated development checkpoint

The resumed build completed successfully in **40m 55s**:
[Windows run 41183692326](https://github.com/swarajsuman321-dev/Analizer/actions/runs/41183692326),
application source `2aa04ce27a8add0ed015cb0443af16586e27bac1`.
The workflow passed native tests, frozen application smoke checks, installer
lifecycle checks, recording acceptance in all three distributions, actual
application updates/workspace recovery, and native validation-report assembly.
It uploaded **ApplianceSignalStudio-Windows-v2.5.0** (424 MB) and
**Windows-build-diagnostics** (206 KB). Open the run's Artifacts section while
signed in to GitHub to download the development packages; retention is 30 days.
The Windows download contains the standalone EXE, portable ZIP, per-user Setup
installer and `validation-v2.5.0.json` with the CI gate reports and package hashes.

Public run status and artifact metadata were verified here; artifact contents
were not independently downloaded or executed in this Linux environment. Exact
native unittest counts were not visible and are not inferred. Five physical
Windows checks remain manual: navigation input, display scaling, mixed-monitor
behavior, keyboard/screen-reader access, and long-running workloads/antivirus.
Permanent observed evidence is recorded in
`docs/validation/v250-windows-build-41183692326.json`.
At this development checkpoint, main and the published 2.4.3 release were
unchanged. The later 2.5.0 main-branch publication is recorded above.

### Repair and local validation

The user explicitly resumed work on 31 October 2026. The previous Windows run
finished with Failure after 23m 9s. Its onefile EXE exited with Windows access
violation 3221225477 during `LAYOUT-2×2-Light-1024`, while restoring panes. The
published main-thread snapshot enters `ViewBoxMenu` / `WidgetGroup.addWidget`
through a newly constructed primary `NavigationViewBox`. Public diagnostic
evidence is retained in `docs/validation/v250-packaged-crash-41169411523.json`.

The app already exposes its own chart context menu and disables framework
transforms. Primary and secondary axes now avoid constructing the unused native
ViewBox menu, and explicitly route right-clicks to the existing app menu.
Two targeted regressions passed: real mouse right-click retains chart actions,
and repeated multi-axis restore/GC preserves ranges/cursors without ever creating
the hidden framework menu. The combined chart-menu, navigation, geometry and
header/hover run passed all 30 tests with fault diagnostics. Full discovery
finished with **609 tests: 604 passed, 5 platform skips, zero failures/errors**
in 381.248 seconds. Supplied-recording acceptance passed **53/53** with zero
runner/callback errors; the 2.5.0 source self-test also passed. Evidence is saved
in `docs/validation/v250-local-menu-fix.json`.

Native validation of source `2aa04ce` subsequently passed as recorded above.
The local evidence file retains its earlier in-progress observation; the native
evidence file records the final result. Documentation-only progress pushes do
not restart the native job.

## Previous pause checkpoint (historical)

The prior pause was requested after completing the following local validation.

Application source checkpoint: `596b6766b9d52185579c1edd91a2cfab254a0dfd`.
The complete fault-enabled local suite finished successfully: **607 tests in
401.977 seconds, 602 passed, 5 platform skips, zero failures/errors**. The
supplied-recording acceptance run passed **53/53**, with zero runner errors,
zero application-callback errors, seven expected safety rejections and five
manual platform checks unrun. The lifecycle-corrected 2.5.0 workbench self-test
also passed. Repeated graph/fullscreen lifecycle validation passed 84 checks.

The already-submitted [Windows run 41169411523](https://github.com/swarajsuman321-dev/Analizer/actions/runs/41169411523)
for source `596b676` was **In progress** when paused; its subsequent failure is
described above. Its installer/EXE/ZIP artifacts and native test results have **not**
been verified here. No release was published or merge to main performed. This
documentation-only checkpoint does not restart that job.

When asked to resume: first read that run's actual conclusion and diagnostics,
verify its native regression, installer, packaged-recording and update/recovery
gates, then inspect the package artifacts. Diagnose any failure before starting
another build. GitHub API access was previously Forbidden in this environment;
public Actions pages expose run status, while detailed logs require sign-in/API
access. Do not infer success from an in-progress run or the existence of a PID.

Local evidence is under `/workspace/analizer-environment/reports/`:
`v250-lifecycle-full-tests.log`, `v250-lifecycle-acceptance/acceptance.json`,
`v250-lifecycle-self-test.json`, and `v250-safe-close-fullscreen-tests.log`.
The broader comparison architecture roadmap below remains unfinished and paused.

## Requirements compared with the current implementation

| Requirement | Existing behavior at 02f0ffa | Remaining work |
| --- | --- | --- |
| CSV timestamps including Excel text literals | Engineering parser supports elapsed units, dates and rollover; direct importer has a separate datetime path. Neither unwraps `="timestamp"`. | Share safe normalization and preserve source text; test both imports. |
| Shared A/B across compatible splits | Workspace propagates cursor changes, but each pane can normalize/clamp the pair to its own samples and viewport. | Keep one time pair; verify unequal lengths and combined readout. |
| Add and arrange blank graphs | Fixed layouts, draggable/resizable layout infrastructure and saved proportions exist. | Add explicit graph creation/removal/reordering with persistence. |
| Inspect all traces at one hover time | Hover finds values for traces in one pane, but marks only the nearest trace. | Shared inspection and per-trace markers across compatible panes. |
| Compare three or more signals | Comparison workspace overlays multiple channels; automatic signal comparison is a two-signal workflow. | Explicit multi-signal comparison and common results. |
| Valve overlap | Generic gap-aware binary/overlap backend and tests exist. | Integrate reviewed actuator selection and results into UI/report workflow. |
| Hide exported cursors by default | Plot, comparison and engineering report renderers draw cursor guides. | Common export setting; preserve times/statistics and on-screen state. |
| Simpler initial workspace | Some panels already fold, but advanced toolbars and fixed-layout choices remain prominent. | Plot-first default and clear Analysis/Comparison purpose. |
| Extensible evidence-based comparison | Existing readers, profiles, KPIs, reports and design prompt provide foundations. | Full inventory, reviewed meaning/scaling, typed/event/stage comparison and shared results; deliver in working slices. |

The recovered conversation describes unfinished v2.5.0 edits that are absent from
this checkout and remote branches. Those progress claims are requirements and
context, not verified current behavior.

## Checkpoints

- Baseline: 578 tests ran, 573 passed, 5 skipped; source workbench self-test passed.
- Timestamp fix completed: direct and engineering imports unwrap complete Excel text literals without evaluating formulas or changing source tables. Direct datetime imports now reuse the engineering clock parser, including midnight rollover.
- Validation: four new timestamp regressions passed; all seven existing minute-coordinate tests passed. Original user CSV is unavailable; synthetic fixtures cover the reported timestamp wrapper format.
- Cursor-free report defaults completed across analysis PDF/PNG/SVG, comparison PDF and engineering PDF renderers. Report Details has an opt-in checkbox for cursor lines and lock markers; saved report metadata retains it. Cursor times, values, statistics and original screen state are preserved.
- Validation: three new export tests passed (including actual rendered artists, retained evidence and preference edits); existing report-details tests passed.
- Final checkpoint validation on the implementation in `f42c205`: full unittest discovery ran 585 tests in 261.364 seconds, 580 passed and 5 skipped, with no failures or errors. The source workbench self-test returned `ok: true`, exercising imports, FFT, workspace save/restore and report exports. The new version remains unreleased; native Windows validation has not been run for these changes.
- The GitHub checkpoint rule is saved in root `AGENTS.md`. All completed source and tests are committed on the development branch.

To include cursor guides in an export, open Report Details & Conclusions and
enable **Include cursor lines and markers in exported plots**, then save the
details. Save the workspace to retain this preference across sessions. Leaving it
unchecked keeps cursor times and statistics while exporting clean plots.

## Implementation checkpoints and remaining release gates

### Confirmed additional timing requirements

The user confirmed source-wide timing: channels from one recording must not move
independently in time, and comparison time zero must be program start rather than
recording start. When start cannot be established from reliable data, require a
reviewed program-start point for each run; preserve original timestamps and
negative pre-program time.

### Shared cursors and program-start checkpoint

- Shared cursor normalization uses the full compatible time-channel extent;
  shorter panes and pan/refresh callbacks cannot clamp the pair. Readout and its
  interval card combine all compatible time panes and retain each channel's owner.
- Same-recording time axes remain linked even with the general axis lock off.
- Align Program Starts provides a source-time point and required confirmation
  evidence for each recording, including a Cursor A shortcut. Every time channel
  receives the same physical offset; original arrays and source tables remain
  unchanged. Masks retain their original samples. Origins survive workspace saves.
- The direct comparison UI now requires those program origins and compares on
  program elapsed time. Missing origins block explicitly. The numerical engine
  retains explicit legacy elapsed/recorded/manual modes for compatibility.
- Focused validation: 4 shared-time regressions, 12 existing navigation/lock tests,
  4 program-origin regressions and 10 comparison-control tests passed. Full
  integration validation remains pending for this checkpoint.

### Flexible graphs, shared hover and multiple-signal comparison

- Add Graph creates a blank active graph without exposing hidden-layout channels.
  Arrange Graphs in the chart menu moves, resizes or removes graphs. Layouts retain
  bindings, proportions and order and support up to 32 retained graphs.
- Shared hover adds a marker on every compatible trace's own value axis, with
  sample coordinates/values in the readout tooltip, without changing A/B.
- Compare Signals supports an explicit reference and multiple candidates (select
  three or more rows, or use Compare more signals in the two-source chooser).
  Every candidate uses the established typed, gap-aware pair engine. Incompatible
  pairs remain visible as blocked with reasons. Same-run signal comparisons are
  supported through the multiple-signal chooser.
- Confirmed actuators receive pairwise simultaneous-ON calculations with separate
  gap limits for each acquisition clock. Cross-run overlap is explicitly timing
  similarity on program time, not physical simultaneous operation.
- Multiple-signal PDF/Excel/JSON bundles share the same computed result. Workbook
  and JSON retain source samples, full difference intervals and events; PDF
  includes program-time plots, summaries, overlap, notes and limitations.
- Engineering comparisons also default to confirmed program origins; advanced
  anchor overrides remain explicit. Ordinary new sessions show Data Portal and
  fold Engineering Controls; saved layouts retain their existing state.
- Focused checks passed: 2 flexible-graph regressions, 5 shared-cursor/hover tests,
  9 existing header/hover tests, 4 multi-comparison tests, 10 comparison-control
  tests, 5 program-origin tests and 33 engineering analytics tests. Full suite,
  source smoke and real-recording acceptance are the next integration gates.
- Integration fixes: removed-recording refresh now filters stale channel IDs
  before collecting shared cursor state; dock visibility callbacks ignore a
  destroyed window during teardown. Source smoke passes after the stale-ID fix.
- The real three-signal worker, result UI and complete report bundle passed an
  end-to-end control test. Its wait uses the existing acceptance runner's explicit
  Python-thread yield so Qt polling cannot starve the report worker.
- The first full integration run exposed assertions for the superseded Engineering
  Controls default. Those checks now verify the approved Data Portal default and
  still test that all advanced panels can reopen and saved layouts win.
- Supplied-recording comparison acceptance now checks missing-origin blocking and
  explicit fixture anchors. Fixture coordinates are labelled test-only and do not
  establish actual program starts of the supplied machine runs. Actual starts
  still require user evidence; the app does not guess them.

### 2.5.0 development build preparation

- Source identity and Windows version resources are 2.5.0; generated offline
  manual and README clearly distinguish this development build from published
  2.4.3 downloads.
- Windows CI now also runs for this recovery branch, producing all three native
  package forms and diagnostics. Release publication remains restricted to main;
  a development-branch push does not publish a release.
- The first full integration run finished with 601 tests, six failures and one
  error (five skips). Four failures asserted the superseded panel defaults; one
  asserted old pan-induced cursor clamping; one used Qt polling that starved a
  background update worker. The error was stale IDs during recording removal.
  These were corrected while preserving behavioral assertions. The revised
  simplified-workbench suite passed 18 tests; updater suite passed 12 with one
  platform skip. Dock teardown callback lifetime was also corrected.
- Acceptance layout coverage is bounded to all original presets plus a custom
  3-graph layout across themes/sizes. An accidental exhaustive run over every
  generated count was stopped and is not a passing result. A separate regression
  constructs 32 graphs and verifies rejection of a 33rd without layout mutation.
- Fresh 2.5.0 full tests and supplied-recording acceptance are running. Source
  self-test has passed at 2.5.0. Native Windows output is not yet verified.
- Native Windows workflow was observed running for source `c3106fb` (Actions run
  41167515858). A follow-up corrects a final acceptance assertion for the new
  folded Engineering Controls default and checks dock tab membership after
  reopening the hidden dock (Qt omits hidden docks from tabifiedDockWidgets).
  The focused default-layout test passes, including reopening and separate Help.
- Documentation-only progress pushes no longer restart native builds. Source,
  tests, bundled manuals and workflow changes still trigger native validation.
- The supplied-recording domain guard now verifies all three cases: frequency
  stays independent, same-source time stays linked even when globally unlocked,
  and two separate synthetic runs can be independently viewed when unlocked.
- Correcting program start after an engineering plot already exists now uses its
  exact retained parent-clock mapping, avoiding a second shift. Missing or
  nonconstant source mappings block with a regeneration instruction. Six origin
  regressions and four multiple-signal tests pass, including this correction.
- Earlier in-flight runs were stopped after these corrections so the final
  checks use one frozen source revision. They are retained as diagnostic output,
  not reported as passing final validations.
- Final local full discovery at `e8fbd37` ran 604 tests in 363.044 seconds:
  599 passed, five platform skips, zero failures/errors. The expected broken-plugin
  rejection logs its intentional TypeError; it is not an application callback error.
- All 53 supplied-recording acceptance checks passed with zero runner errors,
  zero application callbacks, seven expected safety rejections and five manual
  platform checks unrun. The separate-run synthetic fixture now retains actual
  source time/value rows, so exact table/index roundtrip is exercised meaningfully.
- Visual review of three synthetic program-aligned runs found pale time-axis
  labels on graphs added after light-theme activation. New graphs now inherit
  the active text color; six shared-time/theme checks and nine header/hover checks
  passed afterward. Six origin checks and four multi-comparison checks also passed
  after distinguishing recording origin from program origin in JSON evidence.
- These final focused changes add one theme regression beyond the 604-test full
  run. Native CI will run the complete current suite; do not report an unexecuted
  605-test local run. The 2.5.0 source workbench self-test passed as well.
- Saved-workspace compatibility review found another timing edge: legacy splits
  could restore conflicting pairs, or a hidden graph could reappear with old
  positions. Linking compatible time graphs now copies the active pair/locks on
  restore/expansion as well as on movement. Seven shared-time/theme regressions
  and all 20 existing comparison-workflow tests passed. The manual documents the
  active-pair migration. Final full discovery for this revision is pending; an
  in-flight prior-revision repeat is diagnostic only.
- A later full-suite run exited with a Qt segmentation fault during selected-graph
  fullscreen restoration. This is a failed validation, not covered by the earlier
  passing run. The isolated 11-test fullscreen suite passed, so lifecycle/sequence
  behavior was investigated rather than dropping the test.
- Confirmed defect: closing a workspace left its plot and canvas-alignment timers
  active. Shutdown now stops timers and hover callbacks without destroying graph
  state needed by fullscreen restoration. Old panes also stop callbacks before
  deferred deletion on workspace restore or failed comparison rollback.
- The lifecycle regression asserts stopped timers and prevents rescheduling after
  close. Three consecutive rounds of flexible graphs and both fullscreen modes
  passed all 84 checks with fault diagnostics enabled; all 20 comparison-workflow
  tests passed, as did the 2.5.0 workbench self-test. A complete fault-enabled suite
  is running for this revision; native build validation remains pending.

The core timing/usability requirements above are implemented, the native
Windows automated gates passed, and 2.5.0 is published. Remaining platform review
includes the five manual Windows checks and user testing of the released packages. The
broader extensible-comparison architecture remains a roadmap: full field inventory,
reviewed semantic/scaling mappings for unfamiliar channels, categorical metrics and
stage-sequence matching are not claimed complete by this regression-focused build.
The original newly supplied CSV/video from the prior account remain unavailable;
its exact CSV wrapper is covered with synthetic regressions.

Historical synthetic baseline cursor reproducer (fixed): create vertical splits with minute-based channels
covering 0–10 and 0–3, bind one to each pane, then set the long pane's A/B to 8/9.
After Qt events, both panes read 3/3. Pane-local normalization and range callbacks
must not overwrite the shared pair; the short channel should read Unknown at 8/9.
The active-pane-only readout and interval-card lookup also need a common
channel-to-pane mapping when combining measurements.

GitHub pushes work with the existing platform authentication. GitHub GraphQL API
access returned Forbidden, so automatic pull-request creation is unavailable in
this environment. Recovery and release branches are pushed; main contains the
released implementation and publication/verification evidence.

## Continuation policy

Commit and push completed development checkpoints on this branch with this record
updated. Preserve useful work before ending a session. Account usage percentage is
not exposed to the agent, so an exact 5% stop threshold cannot be monitored.
Do not describe a development push as a published installer release. Native
Windows packaging, installer and update/recovery gates remain required for release.
