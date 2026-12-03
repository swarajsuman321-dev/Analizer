# Analysis workflow recovery

Published release: **2.5.1**, independently verified on 2 November 2026.
Current release branch: `release/2.5.1`; recovered development branch:
`feature/recover-analysis-workflow`.

## 3 December 2026: direct-download timing investigation

The user reports that updating 2.5.0 to 2.5.1 works, while directly downloading
2.5.1 does not, and explicitly authorized accessing GitHub to fix the issue.
Investigation and development are on `fix/timestamp-import-2026-12-03`.
The user clarified that **only the automatically restored analysis works**;
opening the original CSV fresh does not. Restore reuses saved coordinates,
whereas fresh import detects them again. The user then supplied the current
failing recording, and its fresh-import defect was reproduced and corrected.
The public release remains 2.5.1; native 2.5.2 packaging is still pending.

**Confirmed cause:** the first heading is BOM-prefixed `时间` (Chinese for time).
The 2.5.1 clock detector removes the encoding marker but recognizes English
headings only, so all 60 channels use samples 0 through 44,206. An isolated
checkout of the published 2.5.1 tag reproduces this behavior. The correction
recognizes normalized exact `时间` as a clock while retaining the original key.

Independent verification of the supplied private CSV now passes for all 60
signals and 44,207 rows. Every coordinate matches separately parsed ISO
timestamps: 9,171.633 seconds / 152.86055 minutes, 3,311 duplicate times and 309
gaps over one second (largest 3,730.691 seconds). All signal values, original
source cells/keys and file hash are unchanged. No uniform interval is imposed.
Only synthetic reproductions are committed; the uploaded CSV stays private.

The actual recording also passes the real source GUI Open handler with empty
settings, Save, Restore in a new empty-settings window and another fresh Open.
Each of the three states verifies every channel's recorded coordinates, original
table, minute-axis labels and unchanged source hash; the last state contains
two complete recordings / 120 channels. This is Linux Qt source execution;
the Windows packaged gate remains separate.

- Downloaded the published standalone EXE again: 155,398,884 bytes, SHA-256
  `1bf61dacd1fdd270d39f29f362a03a0d315ba29e17341f01e99200d26615007d`.
  The standalone updater validates the same release asset, size and hash.
- Inspected Python code inside that EXE. Its `app_ingestion`, `app_data`,
  `app_time_units`, `app_simulation`, `app_workspace_io`, `app_version`,
  `app_workbench` and `app_updates` bytecode matches the current source after
  excluding build-path metadata. The bundled version is 2.5.1, dated 2026-11-02.
- Reused the two original private November CSV recordings. Current source and
  the actual EXE's extracted importer code both import 1,685/1,882 rows and
  11/8 signals with minute coordinates, spans of 168.402/188.103 seconds and a
  median interval of 0.100 seconds. This executes bundled Python code with the
  matching local pandas 2.2.3/NumPy 2.3.5 dependencies; it is not execution of
  the Windows EXE. The private recordings are not added to Git.
- All 14 existing CSV-literal and time-unit regressions passed locally after
  installing the required Qt dependencies in an isolated environment.
- Both launch paths use the same workbench and importer. The update restart
  additionally restores a recovery workspace and its existing coordinate
  arrays. No persistent automatic CSV time-column setting was found. The user's
  restored-only clarification is consistent with a fresh-import difference;
  the later supplied recording established the unrecognized Chinese heading.
- The EXE's extracted GUI code also passed the actual Open Data Files handler
  with empty settings and the two original recordings: 19 channels, two
  time/minute panes, zero application errors. This is still Linux Qt execution,
  not a native Windows process.
- Closed a packaged-test coverage gap: the shared workbench smoke test initially
  exercises a fresh GUI import of a synthetic BOM-prefixed, Excel-text-literal
  timestamp CSV, real save/restore handlers, and another fresh import after
  restoration. It checks source bytes/text, all six rows and two channels,
  minute coordinates/axis labels, a 0.50075-second span and submillisecond
  differences with separate empty settings directories. The focused unittest
  passed (1 test), and the complete source workbench self-test passed. The
  completed development smoke now runs four formats: combined datetime,
  padded/BOM separate Date+Time, compact YYYYMMDD with clock text and exact
  `时间`. The Chinese fixture preserves duplicate times, irregular fractional
  intervals and a 120-second gap. All formats run fresh Open, Save, a new-window
  Restore and another Open; the shared four-format regression passed.
- The unchanged published EXE passed the native Windows diagnostic in
  [run 47046157463](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47046157463).
  This launches the actual hash-verified EXE with isolated settings, opens and
  saves through its native dialogs, checks the independently read workspace,
  restores it and opens the CSV again. Both imports preserve six rows, two
  signals, minute coordinates and the synthetic fixture's 0.5005-second span.
  The synthetic source bytes and timestamp strings are unchanged. The harness
  does not import application modules. See
  `docs/validation/csv-fresh-download-2026-12-03.json`. This covers restoration,
  not the complete 2.5.0-to-2.5.1 updater transaction or the later supplied CSV's
  Chinese heading. The earlier passing English timestamp fixture does not
  contradict the now reproduced defect.

### Development 2.5.2: fresh coordinate import

The exact Chinese-heading defect and three additional fresh-import defects were
reproduced and corrected in source:

- Exact `时间` matching works with or without BOM/whitespace. Source keys stay
  unchanged; longer labels describing remaining time are not matched as clocks.

- Encoding markers or surrounding whitespace on separate Date/Time headings
  could prevent pairing and lose subsecond timing. All clock-heading matching
  now normalizes only the match and retains the original source keys and text.
- Numeric YYYYMMDD dates paired with clock text could be interpreted as elapsed
  date-number seconds. Paired calendar parsing now retains the clock, including
  fractional seconds. Invalid or missing calendar cells remain in the source
  table and are excluded only from the time projection. Explicit choices win.
- A known simulator export with an encoding marker on its time heading could
  lose the established minutes convention and compress the clock by 60 times.
  The existing simulator signature now uses the original normalized clock key.

`ingest_table` reprojects a retained table without rereading its file. It records
automatic, explicit-column or sample coordinate selection, allowing ordinary
Open to review only new automatic sample fallbacks. The coordinate-review UI
lets the user choose the time column and recorded unit, or Keep sample numbers,
for each affected table before adding the batch. Cancellation leaves the existing
workspace unchanged. No sampling rate is guessed; restored
workspaces and explicit sample imports keep their saved choices.

Independent review also verified that short malformed compact dates cannot be
accepted as different calendar dates, and sparse numeric time columns retain
their explicit unit and nonzero coordinate origin. The complete selected column
is checked before reprojection; a bounded preview cannot cause an implicit unit.
All 12 focused coordinate-review GUI tests pass, including real worker execution,
single merge, cancellation, mixed batches and separate ZIP table choices.

An earlier backend checkpoint passed 60 focused tests together (CSV timestamp
literals, minute coordinates, workbench core, CSV comparison and simulation
packages). Both earlier private CSV files were rechecked with unchanged source
tables/file hashes, all rows and signals, a 0.100-second median interval and their
original 168.402/188.103-second spans. The final CSV suite now has 16 passing
tests after independent review and the actual Chinese-heading reproduction.
Development identity/manual are 2.5.2;
the public release and update feed remain 2.5.1.

The complete 2.5.2 source application self-test passed, including all four fresh
CSV/restore formats, manual/version identity and export/engineering checks.
The complete Linux source suite also passed: 640 tests in 488.043 seconds,
635 passed and five native-Windows-only skips, no failures or expected failures.

The first native Windows PR run
[47048458019](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47048458019)
passed initial native interaction checks, all 12 coordinate-review tests and all
16 CSV tests. Full discovery then exited with Windows access violation
3221225477 in the existing desktop offscreen-cursor restoration test. Packaging,
installer, packaged acceptance and update/recovery gates did not run; no new
download was produced. Its diagnostics contain only the abruptly ending build
log. Enable Python fault handling for the next native run to capture the crash
location; do not dismiss this failure or treat the build as validated.

Fault-enabled rerun
[47049321585](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47049321585)
reproduced the access violation. Its stack locates the fault in
`ThemeController.apply` at the global `QApplication.setStyleSheet` call, while
constructing the next workbench in test setup, before the cursor test body.
The preceding legacy workspace-restoration test passed. This narrows the
investigation to window/style lifetime rather than CSV parsing.

A bounded follow-up found five standalone coordinate dialogs left pending
DeferredDelete in the new tests. Their teardown now explicitly drains deferred
deletions and asserts that no coordinate dialog survives. The 12 coordinate
tests plus both relevant desktop cursor/restore tests pass together (14 tests).
This is a test-cleanup correction, not an established cause of the native crash;
no product lifetime changes are justified without its execution stack.

Next: rerun native discovery with the verified dialog-test cleanup to isolate
its effect, then finish all Windows packaging gates. Consider a product change
only if supported by the remaining native evidence. The complete source gate
has finished successfully.
Do not silently rewrite restored sample coordinates: deliberate
sample imports and failed legacy clock detection are not distinguished in old
workspace data.

## Current status: 2.5.1 published; corporate export delivery validated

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
  that heading, so all 8 signals incorrectly use sample coordinates 0–1393.
- The CSV clock-heading matcher now ignores the BOM and surrounding whitespace
  while retaining original source keys and text. The user confirmed other files
  already import correctly, so the fix retains the existing clock-selection and
  parsing rules rather than extending them to new heading/value heuristics.
  The supplied file now imports all 1,394 timestamps and 8 signals on a minute
  axis over 139.599 seconds, preserving milliseconds and original source text.
- Same-recording sample graphs now share X ranges, A/B positions, hover/readout
  and fit bounds. Real horizontal drags from either pane move its aligned group
  with the general time lock off; unrelated sample recordings and frequency
  results remain independent. Pan does not move A/B or change stored samples.
- Source `cfaaf9c92e294f7b14e432e0d1a7647232996849` passed complete discovery:
  **617 tests in 328.478 seconds, 612 passed, 5 platform skips, zero failures or
  errors**. All 102 focused checks passed, and the source workbench self-test
  passed. Exact-file GUI acceptance passed all nine checks with zero callback
  errors, including real horizontal drags from either graph, shared A/B, all
  eight readout rows and unchanged source arrays/table/file. Private CSV data
  stays outside Git; the BOM fixture uses synthetic timestamps and values.
- A compatible CSV copy removes only the three-byte BOM and preserves every
  subsequent byte. It was verified using the released 2.5.0 importer: 1,394
  timestamps and 8 signals load as minutes over 139.599 seconds. The private copy
  is in the workspace output directory, not Git. Reopen it as a new recording;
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
- Validation: four new timestamp regressions passed; all seven existing minute-coordinate tests passed. Original user CSV is unavailable; fixtures reproduce the exact wrapper format and 8.85127-minute span from the handoff.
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

Historical baseline cursor reproducer (fixed): create vertical splits with minute-based channels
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
