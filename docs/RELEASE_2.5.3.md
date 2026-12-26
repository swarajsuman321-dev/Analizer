# Appliance Signal Studio 2.5.3 release promotion

Status: publication requested on 26 December 2026; the dedicated publication
workflow must complete before this record claims a public release.

The user confirms the managed app opens and again requests the latest release.
Promote the actual tested Windows builds and explicitly disclose **UNSIGNED**
publisher status. Trusted signing remains pending an authorized certificate or
company signing service. A later signed build needs a separately versioned
release; do not replace these immutable runtime files.

## Exact builds

- Application source: `d2129e71447163c5ed406958bab319b6305e5923`, version 2.5.3.
- Ordinary native run: `47989376215`, artifact `16137673081`, 444,654,633 bytes,
  SHA-256 `015ab6ab0978a505be1e0515ada6db09790a9ecfdf2631988f83e23222c7a17c`.
- Managed native run: `47989370972`, artifact `16136852997`; its saved delivery
  and native reports are in `docs/validation/managed-v2.5.3-*.json`.
- Managed ZIP: 156,315,861 bytes, SHA-256
  `f1e1fdea197505e53444759be5675ee281054ee7db3b87c50d9eb45424d02034`.

The publication job verifies both successful native runs and artifact/source
identities, both outer ZIP hashes/CRC, each actual ordinary runtime against its
native report, the managed ZIP against its original native report and layout,
and the bundled manual against the release source. It checks all four project
EXE entrypoints with Windows Authenticode and requires the expected NotSigned
state before applying the unsigned release label.

The job prepares all fourteen assets in a draft, verifies uploaded asset
sizes/SHA-256 through the release API, then marks `v2.5.3` public/final/latest.
Existing public releases or different existing draft assets cannot be replaced.
The three ordinary update manifests still point to their matching package
editions. The managed edition deliberately has no self-update feed.

The working managed ZIP is not rebuilt or repacked; its included deployment
guide retains its development-build wording. The public notes explain the
promotion. The actual source/native evidence and manual platform limitations
are retained. User-confirmed startup is not described as complete corporate
policy certification or native interactive folder-picker coverage.

The first promotion attempt stopped before publication on the ordinary report's
different source commit: that workflow was triggered by pull_request and used a
synthetic merge commit. Promotion now requires GitHub's actual complete Git tree
for the compiled commit to equal the managed release source tree exactly. It
preserves the original ordinary evidence unchanged alongside combined release
evidence and records both source commits. A different tree remains a hard error.

Four new ordinary-promotion tests and seven existing candidate-provenance/
publication-boundary tests pass locally. These are release-tool tests; they do
not replace or inflate the original native test counts.
