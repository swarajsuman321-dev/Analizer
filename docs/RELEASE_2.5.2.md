# Appliance Signal Studio 2.5.2 — fresh recording time import

**Published and independently verified on 3 December 2026.** Installed Setup,
standalone EXE and portable ZIP share the tested source and matching update
feeds. See the [release downloads](https://github.com/swarajsuman321-dev/Analizer/releases/tag/v2.5.2)
and [permanent native/public evidence](validation/release-v2.5.2.json).

Release source: [`aab064ad337fdfe9fe4bd8fd34a3ee95f314cbc9`](https://github.com/swarajsuman321-dev/Analizer/commit/aab064ad337fdfe9fe4bd8fd34a3ee95f314cbc9).
[Windows release run 47067501117](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47067501117)
passed that exact revision and published v2.5.2. The public release tag resolves
to the same source. Documentation-only verification updates do not change the
released binaries or their source revision.

Installed Setup, standalone EXE and portable ZIP use the same application
implementation. This patch corrects additional fresh-import clock detection
cases and adds an explicit coordinate choice when ordinary Open would otherwise
use sample numbers. Restored workspaces retain their saved coordinates.

## Fresh recording time detection

The automatic clock matcher now recognizes the exact Chinese heading `时间`,
including surrounding whitespace and an initial UTF-8 encoding marker. Matching
keeps the original column name and source text. Longer headings describing
remaining time are not treated as recording clocks merely because they contain
the same characters.

Related corrections cover separate Date/Time headings with encoding markers or
padding, and numeric `YYYYMMDD` dates paired with clock text. The importer combines
calendar dates with their clock values instead of treating the date as elapsed
seconds. Malformed compact dates remain invalid. Sparse numeric clocks honor the
selected unit and retain their nonzero starting coordinates. Recognized simulator
exports whose time is already in minutes continue to use minutes.

Recorded fractional intervals, duplicate timestamps and gaps are preserved.
Displayed time coordinates use minutes; the original source tables, timestamp
strings and measurement values remain available without resampling. Recognized
numeric clock headings retain their existing unit rules: declared units take
precedence, and the existing seconds default remains when no unit is declared.

## Choose recording time during ordinary Open

If a newly opened table has no recognized clock and would fall back to sample
numbers, **Choose recording time** appears before the import is added:

- Choose the original source column that records time, or **Keep sample numbers**.
- For numeric time values, choose their recorded unit: **Seconds (s)**,
  **Milliseconds (ms)**, **Microseconds (µs)**, **Minutes (min)** or **Hours (h)**.
  A declared time unit may be preselected. An ambiguous numeric column does not
  default to seconds in this review.
- Timestamp text can use its detected parsing. The unit selector remains
  available when the preview is blank or textual; the full selected column is
  checked before addition, so numeric values outside the preview still require
  a recorded unit.
- **Keep sample numbers** explicitly retains sample coordinates. No sampling
  interval or sampling frequency is inferred.

Each affected table receives its own choice, including tables within a ZIP or
workbook. All choices are collected before a background worker prepares the
complete import. **Cancel import**, or cancellation of that worker, preserves
the existing workspace without adding a partial batch. The worker uses retained
source tables rather than rereading files during this review.

Recognized clocks, native TDMS imports and deliberate sample imports keep their
existing paths. The existing **Tools → Data → Import with coordinate settings**
route remains available for manual imports.

## Updating and reopening recordings

After updating, use **Open** to import the original recording again when applying
the corrected clock detection. Restoring an older workspace loads the coordinate
arrays saved with that workspace; it does not reimport the source file or silently
convert saved sample coordinates. Deliberate sample imports and older failed
clock detection cannot be distinguished reliably in historical workspaces.

Recording time and program time remain separate. Use **Align Program Starts** to
confirm the actual program-start event before comparing runs on program time.

**About → About / Updates → Check for updates → Download update → Install
update & restart** uses the feed appropriate to the installed,
standalone EXE or complete standalone folder edition. Recovery workspaces,
personal settings and original recordings retain the established update
preservation behavior. See the [installed and standalone policy](DUAL_DISTRIBUTION_POLICY.md)
and [installer guide](WINDOWS_INSTALLER.md).

## Verification and delivery

The final native suite ran **640 tests in 466.553 seconds: 639 passed, one skipped,
zero expected failures and no failures or errors**. All three frozen-application
smokes passed: standalone folder, standalone EXE and independent EXE restart.

Each smoke exercised four synthetic clock formats through fresh Open, Save,
Restore with separate empty settings, and a second fresh Open: combined datetime
with an encoding marker, padded separate Date/Time, compact calendar date plus
clock, and exact `时间` with duplicate times and unequal intervals. All three
smokes verified the complete format set, minute coordinates, plot labels and
source preservation. Coordinate-review regressions also cover explicit units,
sample choice, multiple source tables, cancellation and real background execution.

| Native gate | Observed result |
| --- | --- |
| Regression discovery and interaction tests | Complete suite passed; 640 tests, one skip, zero expected failures |
| Standalone folder, standalone EXE and independent restart smoke | All passed, including all four fresh-import/save/restore clock formats |
| Installer lifecycle | 7 checks passed |
| Packaged recording acceptance | 53/53 checks passed in each of standalone EXE, standalone folder and installed editions; no unmet checks, runner errors or application-callback errors |
| Actual application updates and workspace recovery | 13 checks passed |
| Native evidence assembly | All gate reports passed for version 2.5.2 and the tested release source, with package sizes and hashes recorded |

Independent public verification matched the release tag to the tested source,
downloaded and hashed all three binaries against native evidence, and compared
latest and versioned update feeds for every edition. The public evidence and
original native gate reports are preserved in
[the permanent release record](validation/release-v2.5.2.json).
Native Windows execution evidence comes from CI; the manual platform checks
listed below remain separate.

## Versioned downloads

Installed Setup, standalone EXE and portable ZIP are published together in the
immutable [v2.5.2 release](https://github.com/swarajsuman321-dev/Analizer/releases/tag/v2.5.2).
The following public package sizes and hashes match the native release report.

| Delivery form | Public file | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| Installed Setup | [ApplianceSignalStudio-Setup-2.5.2.exe](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.2/ApplianceSignalStudio-Setup-2.5.2.exe) | 135,347,831 | `4ef8075b803781888fc6ca9336f2c6591fe10f80045528984e5c4c0ad0368b8d` |
| Standalone EXE | [ApplianceSignalStudio.exe](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.2/ApplianceSignalStudio.exe) | 155,407,923 | `9242117ac44ea341d61e0cd2c8c833ea3400eeaeb5b79175b1df82bb4eceb96f` |
| Portable ZIP | [ApplianceSignalStudio_Portable.zip](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.2/ApplianceSignalStudio_Portable.zip) | 156,252,662 | `3784a5e44827f24d23a6d9b7d45c822a5d892a8c74ca4884adaa2f8e1413b38e` |

[Version 2.5.2 manual](../manuals/v2.5.2.md)
· [Published manual asset](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.2/v2.5.2.md)
· [Original native release evidence](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.2/validation-v2.5.2.json)

## Remaining platform limitations

The installer is unsigned. Automated Windows validation does not replace the
five existing manual platform checks, which remain unrun:

- Physical wheel, box selection and keyboard navigation in every zoom mode.
- Windows display scaling at 100%, 125%, 150% and 200%.
- Movement between monitors with different scaling and graphics drivers.
- Keyboard-only task completion and screen-reader announcements.
- Long-running acquisition-sized workloads and antivirus-policy interaction.

The native reports retain further scope limits: installer checks use the CI
runner account and registry-scope verification, not a separate standard-user
login or a clean machine without Python. Update/recovery checks invoke the
current production updater against pinned prior-version GUIs; they do not click
the prior binary's update UI. Restoring installation registration and shortcuts
after an installed late-failure fallback requires rerunning the previous official
Setup. The original reports retain these limitations alongside the passing gates.

Publication remains restricted to the original GitHub.com repository. Corporate
copies need their own reviewed server, runner and release/update-feed settings
before enabling publication; application updates continue to use the established
GitHub.com feeds.
