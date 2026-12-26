"""Reject changed provenance and public-release replacement before staging."""
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from scripts import prepare_managed_release as release


class ManagedReleaseTests(unittest.TestCase):
    def origin(self):
        return ({'status': 'completed', 'conclusion': 'success', 'head_sha': release.SOURCE},
                {'id': release.ARTIFACT_ID, 'expired': False,
                 'size_in_bytes': release.DELIVERY['artifact_bytes'],
                 'digest': 'sha256:' + release.DELIVERY['artifact_sha256'],
                 'workflow_run': {'id': release.RUN_ID, 'head_sha': release.SOURCE}})

    def test_only_successful_exact_source_and_unexpired_artifact_are_accepted(self):
        run, artifact = self.origin()
        release.verify_origin(run, artifact)
        for key, value in (('conclusion', 'failure'), ('status', 'in_progress'), ('head_sha', 'a'*40)):
            changed = dict(run, **{key: value})
            with self.subTest(key=key), self.assertRaises(ValueError):
                release.verify_origin(changed, artifact)
        for key, value in (('expired', True), ('id', 1), ('digest', 'sha256:'+'0'*64), ('size_in_bytes', 1)):
            changed = dict(artifact, **{key: value})
            with self.subTest(key=key), self.assertRaises(ValueError):
                release.verify_origin(run, changed)
        changed = copy.deepcopy(artifact)
        changed['workflow_run']['id'] = 1
        with self.assertRaises(ValueError):
            release.verify_origin(run, changed)

    def test_public_release_or_other_source_draft_cannot_be_replaced(self):
        release.assert_replaceable_draft({'isDraft': True, 'targetCommitish': release.SOURCE})
        for record in ({'isDraft': False, 'targetCommitish': release.SOURCE},
                       {'isDraft': True, 'targetCommitish': 'b'*40}, {}):
            with self.subTest(record=record), self.assertRaises(ValueError):
                release.assert_replaceable_draft(record)

    def test_identical_asset_is_skipped_but_changed_or_unsigned_replacement_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            package = Path(temporary) / 'ApplianceSignalStudio_Managed.zip'
            package.write_bytes(b'candidate fixture')
            asset = {'name': package.name, 'size': package.stat().st_size,
                     'digest': 'sha256:' + release.digest(package)}
            record = {'isDraft': True, 'targetCommitish': release.SOURCE, 'assets': [asset]}
            self.assertEqual(release.candidate_uploads(record, [package]), [])
            for changed in ('sha256:' + '0'*64, None):
                asset['digest'] = changed
                with self.assertRaises(ValueError):
                    release.candidate_uploads(record, [package])

    def test_public_release_cannot_receive_even_a_new_candidate_asset(self):
        with tempfile.TemporaryDirectory() as temporary:
            asset = Path(temporary) / 'candidate.json'
            asset.write_text('{}', encoding='utf-8')
            with self.assertRaises(ValueError):
                release.candidate_uploads({'isDraft': False, 'targetCommitish': release.SOURCE, 'assets': []}, [asset])

    def fixture(self, directory, *, changed_report=False, duplicate=False):
        inner = io.BytesIO()
        prefix = 'ApplianceSignalStudio/'
        with zipfile.ZipFile(inner, 'w') as archive:
            archive.writestr(prefix+'ApplianceSignalStudio.exe', b'fixture only, not a Windows executable')
            archive.writestr(prefix+'_internal/python312.dll', b'synthetic runtime identity')
            archive.writestr(prefix+'MANAGED_DEPLOYMENT.md', 'synthetic guide')
            archive.writestr(prefix+'managed-deployment.json', json.dumps(
                {'product': 'Appliance Signal Studio', 'schema': 1, 'mode': 'managed'}))
        body = inner.getvalue()
        identity = {'files': 4, 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
        report = {'ok': True, 'version': release.VERSION, 'source_commit': release.SOURCE,
                  'archive': identity}
        actual = dict(report)
        if changed_report:
            actual['ok'] = False
        outer = directory / 'artifact.zip'
        with zipfile.ZipFile(outer, 'w') as archive:
            archive.writestr('dist/ApplianceSignalStudio_Managed.zip', body)
            archive.writestr('build/managed-validation/managed-validation.json', json.dumps(actual))
            if duplicate:
                archive.writestr('other/managed-validation.json', json.dumps(actual))
        expected = {'artifact_bytes': outer.stat().st_size, 'artifact_sha256': release.digest(outer),
                    'archive': identity}
        return outer, expected, report

    def test_exact_candidate_is_extracted_to_named_output_without_repacking(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            outer, expected, report = self.fixture(root)
            package, actual = release.extract_candidate(outer, root/'output', expected_delivery=expected, expected_report=report)
            self.assertEqual(actual, report)
            self.assertEqual(release.digest(package), expected['archive']['sha256'])
            self.assertEqual(package.name, 'ApplianceSignalStudio_Managed.zip')

    def test_changed_artifact_or_native_report_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            outer, expected, report = self.fixture(root)
            outer.write_bytes(outer.read_bytes() + b'tampered')
            with self.assertRaises(ValueError):
                release.extract_candidate(outer, root/'output', expected_delivery=expected, expected_report=report)
            outer, expected, report = self.fixture(root, changed_report=True)
            with self.assertRaises(ValueError):
                release.extract_candidate(outer, root/'output', expected_delivery=expected, expected_report=report)

    def test_duplicate_named_evidence_cannot_hide_another_native_report(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            outer, expected, report = self.fixture(root, duplicate=True)
            with self.assertRaises(ValueError):
                release.extract_candidate(outer, root/'output', expected_delivery=expected, expected_report=report)


if __name__ == '__main__':
    unittest.main()
