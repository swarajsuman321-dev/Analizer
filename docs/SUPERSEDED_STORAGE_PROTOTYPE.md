# Superseded source experiment — do not build or publish

This branch preserves an initial 22 December 2026 experiment against main
`1a8836e`. It is not the implementation selected for delivery. Its application
version remains 2.5.2 and it must not replace published 2.5.2 binaries.

The existing managed 2.5.3 implementation was subsequently recovered from
`fix/managed-portable-storage-2026-12-08`, native source `d2129e7`, open PR #4.
That implementation provides explicit data-folder selection, a true managed
folder runtime and managed update/plugin controls. Use it and the recovery
checkpoint on `fix/standalone-storage-recovery-2026-12-22` for continued work.

This earlier automatic-fallback design was not selected. It lacks the managed
deployment design and has no native package validation. Its 17 focused Linux
source tests passed; no full suite, Windows build or release is claimed for it.
The archive exists only to preserve development continuity. Do not merge it over
the recovered managed implementation.
