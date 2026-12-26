# Appliance Signal Studio 2.5.3

Published final/latest on 26 December 2026:
[v2.5.3](https://github.com/swarajsuman321-dev/Analizer/releases/tag/v2.5.3).

[PR #4](https://github.com/swarajsuman321-dev/Analizer/pull/4) is merged into main
as `53950ba5928660f3abb92adb3a31a81aa940494f`. The native-tested release commit
remains an ancestor of main; runtime/build/test files are unchanged by the
final release-documentation checkpoints.

**Windows publisher signing: UNSIGNED.** All four project entrypoints were
checked with Windows Authenticode and report NotSigned. Trusted signing needs
an authorized certificate/service and a separately versioned future release;
these published runtime bytes must not be replaced.

## Downloads

| Edition | Download | Storage/use |
| --- | --- | --- |
| Managed standalone | [Managed ZIP](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.3/ApplianceSignalStudio_Managed.zip) | Recommended for the reported corporate-PC case; adjacent AnalyzerData or explicit approved folder. Plugins and self-updates are disabled. |
| Installed | [Setup](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.3/ApplianceSignalStudio-Setup-2.5.3.exe) | Normal per-user installation and matching installer update feed. |
| Standalone EXE | [EXE](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.3/ApplianceSignalStudio.exe) | Ordinary onefile edition and its matching update feed. |
| Standalone folder | [Portable ZIP](https://github.com/swarajsuman321-dev/Analizer/releases/download/v2.5.3/ApplianceSignalStudio_Portable.zip) | Ordinary complete folder edition and its matching ZIP update feed. |

Extract managed/portable packages completely into a new folder. Keep the entire
runtime together. Managed data-folder selection does not relocate executable
code, alter Windows policy, change system TEMP/TMP or guarantee every Windows/
third-party component avoids the system drive. Original data is not moved or
deleted. A custom data location should be retained in an explicit shortcut using
`--data-dir` for later launches. See [deployment details](MANAGED_DEPLOYMENT.md).

## Validation and source provenance

[Publication run 51951135390](https://github.com/swarajsuman321-dev/Analizer/actions/runs/51951135390)
verified both successful native Windows builds and promoted their exact tested
bytes. The working managed package was not rebuilt or repacked. The user reports
it now opens on the affected PC; this is not a full corporate-policy certificate.

- Ordinary native run `47989376215`: 688 source tests, 687 passed and one skipped;
  all installer, packaged recording and actual application update/recovery gates
  passed.
- Managed native run `47989370972`: 688 source tests, 687 passed and one skipped;
  two complete frozen GUI self-tests passed with adjacent and custom data roots,
  verifying actual temporary/cache locations and unchanged runtime payloads.
- Source/release tag: `d2129e71447163c5ed406958bab319b6305e5923`.
- Ordinary compiled PR merge source: `706cf171934de01f33320d06b18c2ecdc7f17745`.
  GitHub confirms that both commits have the identical complete Git tree
  `e15b976bcee683eb60dce8109530a3c30e064f29`. The original ordinary report is
  preserved as a separate public asset; the combined report records both IDs.
- The first promotion attempt stopped on that commit-ID difference. It did not
  publish a release. The corrected gate requires exact full-tree equality;
  four promotion and seven staging/provenance tests pass.

The native suite is not counted twice as unique tests. Original build dates and
manual-test limits remain in the evidence. The managed guide inside the ZIP
retains its development-build wording; the release promotes those verified
artifact bytes without changing runtime content.

## Independent public verification

GitHub reports v2.5.3 as public, final and latest. The tag resolves to the exact
managed tested source above. All fourteen release-asset SHA-256 identities match
the published checksum list/API metadata. Eleven assets were independently
downloaded and hashed here, including the managed ZIP. Its 2,599 files passed
CRC/layout verification; the EXE hash and bundled/public manual and guide match.
The other three runtime identities were checked against the native evidence and
public asset digests, not described as fresh local downloads.

All three latest and three versioned ordinary updater feeds return 2.5.3 and
the exact matching binary size/hash/URL. The managed edition intentionally has
no in-app update feed.

Permanent records:

- [Combined native evidence](validation/release-v2.5.3.json)
- [Public verification](validation/public-v2.5.3-verification.json)
- [Actual Windows signature results](validation/windows-signatures-v2.5.3.json)

Published assets include checksums, all three manifests, both original native
evidence records, combined evidence, signature results, the manual and managed
deployment instructions. Five manual platform checks and native interactive
folder-picker coverage remain unperformed. A future trusted signed build needs
a new version rather than replacing v2.5.3 downloads.
