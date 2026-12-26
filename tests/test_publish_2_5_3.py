"""Release promotion must reject stale provenance and altered tested files."""
import copy
from pathlib import Path
import tempfile
import unittest
from scripts import publish_2_5_3 as release


class ReleasePromotionTests(unittest.TestCase):
    def test_pr_merge_commit_is_accepted_only_with_identical_complete_git_tree(self):
        compiled='b'*40
        tree='c'*40
        def same(sha):return {'tree':{'sha':tree}}
        proof=release.verify_source_equivalence(compiled,same)
        self.assertEqual(proof['ordinary_compiled_source_commit'],compiled)
        self.assertEqual(proof['release_source_commit'],release.SOURCE)
        self.assertEqual(proof['identical_complete_git_tree'],tree)
        def different(sha):return {'tree':{'sha':tree if sha==release.SOURCE else 'd'*40}}
        with self.assertRaises(ValueError):release.verify_source_equivalence(compiled,different)
        with self.assertRaises(ValueError):release.verify_source_equivalence('main',same)

    def test_native_ordinary_source_and_artifact_identity_are_required(self):
        run={'status':'completed','conclusion':'success','head_sha':release.SOURCE}
        artifact={'id':release.ORDINARY_ARTIFACT,'expired':False,
            'size_in_bytes':release.ORDINARY_BYTES,'digest':'sha256:'+release.ORDINARY_DIGEST,
            'workflow_run':{'id':release.ORDINARY_RUN,'head_sha':release.SOURCE}}
        release.verify_ordinary_origin(run,artifact)
        for key,value in [('head_sha','b'*40),('status','in_progress'),('conclusion','failure')]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                release.verify_ordinary_origin({**run,key:value},artifact)
        for key,value in [('expired',True),('digest','sha256:'+'0'*64),('id',1)]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                release.verify_ordinary_origin(run,{**artifact,key:value})

    def fixture(self,directory):
        artifacts={}
        for kind,name in release.ORDINARY_FILES.items():
            path=directory/name;path.write_bytes(('synthetic identity '+kind).encode())
            artifacts[kind]={'filename':name,'bytes':path.stat().st_size,'sha256':release.managed.digest(path)}
        return {'version':release.VERSION,'source_commit':release.SOURCE,'native_gate_reports_passed':True,
            'native_unit_tests':{'status':'passed','tests_run':688,'skipped':1},'artifacts':artifacts,
            'native_gate_reports':{name:{'report':{'ok':True,'version':release.VERSION}} for name in release.GATES}}

    def test_changed_or_missing_native_gate_stops_promotion(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary);record=self.fixture(directory)
            release.verify_ordinary_evidence(record,directory)
            for key,value in [('source_commit','c'*40),('native_gate_reports_passed',False),('version','2.5.2')]:
                with self.subTest(key=key),self.assertRaises(ValueError):
                    release.verify_ordinary_evidence({**record,key:value},directory)
            changed=copy.deepcopy(record);changed['native_gate_reports'].pop(next(iter(release.GATES)))
            with self.assertRaises(ValueError):release.verify_ordinary_evidence(changed,directory)
            changed=copy.deepcopy(record);next(iter(changed['native_gate_reports'].values()))['report']['ok']=False
            with self.assertRaises(ValueError):release.verify_ordinary_evidence(changed,directory)

    def test_modified_runtime_bytes_cannot_be_promoted(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary);record=self.fixture(directory)
            (directory/'ApplianceSignalStudio.exe').write_bytes(b'changed candidate')
            with self.assertRaises(ValueError):release.verify_ordinary_evidence(record,directory)


if __name__=='__main__':unittest.main()
