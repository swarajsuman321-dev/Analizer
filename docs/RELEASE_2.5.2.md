# Appliance Signal Studio 2.5.2 — fresh recording time import

**Release candidate: final main-branch Windows validation and publication are
pending.** The development build passed native Windows validation, but this
record does not yet certify published 2.5.2 downloads or updated public feeds.
The final release source, workflow result and public artifact verification must
be recorded after the release workflow completes.

PR #3 has been merged to main as
`aab064ad337fdfe9fe4bd8fd34a3ee95f314cbc9`.
[Final Windows run 47067501117](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47067501117)
is in progress; its outcome and public downloads have not yet been verified.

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

Once 2.5.2 is published, **About → About / Updates → Check for updates → Download
update → Install update & restart** uses the feed appropriate to the installed,
standalone EXE or complete standalone folder edition. Recovery workspaces,
personal settings and original recordings retain the established update
preservation behavior. See the [installed and standalone policy](DUAL_DISTRIBUTION_POLICY.md)
and [installer guide](WINDOWS_INSTALLER.md).

## Verification and release gates

[Development Windows run 47049980718](https://github.com/swarajsuman321-dev/Analizer/actions/runs/47049980718)
passed **640 tests: 639 passed, one skipped, zero expected failures**, plus all
**53 packaged recording checks in each edition**, **7 installer lifecycle
checks**, and **13 actual application update/workspace-recovery checks**.
The development evidence is preserved in
[the native build report](validation/build-v2.5.2-csv-import.json).
These are completed development results; final release validation is pending.

The shared source and frozen-application smoke exercises four synthetic clock
formats through fresh Open, Save, Restore with separate empty settings, and a
second fresh Open: combined datetime with an encoding marker, padded separate
Date/Time, compact calendar date plus clock, and exact `时间` with duplicate times
and unequal intervals. Checks verify minute coordinates, plot labels and source
preservation. Coordinate-review regressions also cover explicit units, sample
choice, multiple source tables, cancellation and real background execution.

The final main-branch workflow must complete every existing automated gate before
publishing the release:

| Gate | Required final result |
| --- | --- |
| Native regression discovery and interaction tests | Successful complete suite; actual test, skip and expected-failure counts recorded |
| Standalone folder, standalone EXE and independent restart smoke | Successful frozen startup and fresh-import/save/restore checks |
| Installer lifecycle | Successful install, repair, upgrade, failure handling and data-preserving uninstall checks |
| Packaged recording acceptance | Complete acceptance contract in standalone EXE, standalone folder and installed editions, with no unmet checks or runner/callback errors |
| Actual application updates and workspace recovery | Successful edition-appropriate update and restored-startup checks |
| Native evidence assembly | Successful reports for the correct version/source and hashes of all three packages |

After publication, verify the public release tag against the tested source,
download and hash all three binaries, check ZIP integrity, compare latest and
versioned update feeds, and verify the published/bundled manual. Final public
sizes and hashes are intentionally pending rather than copied from the
development artifact.

## Versioned downloads

The following links are the intended public locations **after publication**.
They are not a claim that the 2.5.2 assets are already available or verified.

| Delivery form | Versioned download |
| --- | --- |
| Installed Setup | [ApplianceSignalStudio-Setup-2.5.2.exe](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.2/ApplianceSignalStudio-Setup-2.5.2.exe) |
| Standalone EXE | [ApplianceSignalStudio.exe](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.2/ApplianceSignalStudio.exe) |
| Portable ZIP | [ApplianceSignalStudio_Portable.zip](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.2/ApplianceSignalStudio_Portable.zip) |

[Release page](https://github.com/swarajsuman321-dev/Analizer/releases/tag/v2.5.2)
· [Version 2.5.2 manual](../manuals/v2.5.2.md)
· [Native release evidence asset](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.2/validation-v2.5.2.json)

## Remaining platform limitations

The installer is unsigned. Automated Windows validation does not replace the
five existing manual platform checks, which remain unrun:

- Physical wheel, box selection and keyboard navigation in every zoom mode.
- Windows display scaling at 100%, 125%, 150% and 200%.
- Movement between monitors with different scaling and graphics drivers.
- Keyboard-only task completion and screen-reader announcements.
- Long-running acquisition-sized workloads and antivirus-policy interaction.

Publication remains restricted to the original GitHub.com repository. Corporate
copies need their own reviewed server, runner and release/update-feed settings
before enabling publication; application updates continue to use the established
GitHub.com feeds.
