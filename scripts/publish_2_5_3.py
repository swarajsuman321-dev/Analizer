"""Promote the exact tested 2.5.3 Windows builds; disclose unsigned status."""
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import prepare_managed_release as managed
from scripts.release_notes import release_notes

VERSION = '2.5.3'
TAG = 'v' + VERSION
REPOSITORY = managed.REPOSITORY
SOURCE = managed.SOURCE
ORDINARY_RUN = 47989376215
ORDINARY_ARTIFACT = 16137673081
ORDINARY_BYTES = 444654633
ORDINARY_DIGEST = '015ab6ab0978a505be1e0515ada6db09790a9ecfdf2631988f83e23222c7a17c'
ORDINARY_FILES = {'standalone-onefile': 'ApplianceSignalStudio.exe',
                  'standalone-folder': 'ApplianceSignalStudio_Portable.zip',
                  'installed-setup': 'ApplianceSignalStudio-Setup-2.5.3.exe'}
GATES = {'onedir_smoke_report.json', 'onefile_smoke_report.json',
         'onefile_restart_smoke_report.json', 'installer_smoke_report.json',
         'packaged_workflows_smoke_report.json', 'application_updates_smoke_report.json'}


def verify_ordinary_origin(run, artifact):
    if (run.get('status'), run.get('conclusion'), run.get('head_sha')) != ('completed', 'success', SOURCE):
        raise ValueError('Ordinary Windows gates did not pass for the tested source')
    if (artifact.get('id') != ORDINARY_ARTIFACT or artifact.get('expired') is not False
            or artifact.get('size_in_bytes') != ORDINARY_BYTES
            or artifact.get('digest') != 'sha256:' + ORDINARY_DIGEST
            or artifact.get('workflow_run', {}).get('id') != ORDINARY_RUN
            or artifact.get('workflow_run', {}).get('head_sha') != SOURCE):
        raise ValueError('Ordinary artifact identity differs from verified native provenance')


def verify_source_equivalence(compiled_source, fetch_commit):
    if not isinstance(compiled_source, str) or not re.fullmatch(r'[0-9a-f]{40}', compiled_source):
        raise ValueError('Native evidence has no exact compiled source commit')
    released = fetch_commit(SOURCE)['tree']['sha']
    compiled = fetch_commit(compiled_source)['tree']['sha']
    if not re.fullmatch(r'[0-9a-f]{40}', released) or compiled != released:
        raise ValueError('Native compiled source and release source have different complete Git trees')
    return {'release_source_commit': SOURCE, 'ordinary_compiled_source_commit': compiled_source,
            'identical_complete_git_tree': released}


def verify_ordinary_evidence(report, directory, *, compiled_source=SOURCE):
    if (report.get('version') != VERSION or report.get('source_commit') != compiled_source
            or report.get('native_gate_reports_passed') is not True):
        raise ValueError('Native evidence does not establish this release/source: '
                         + repr({key: report.get(key) for key in ('version', 'source_commit', 'native_gate_reports_passed')}))
    units = report.get('native_unit_tests', {})
    if units.get('status') != 'passed' or units.get('tests_run', 0) <= 0 or units.get('expected_failures', 0):
        raise ValueError('Complete native source suite did not pass')
    gates = report.get('native_gate_reports', {})
    if set(gates) != GATES:
        raise ValueError('An ordinary native release gate is missing')
    for gate in gates.values():
        if gate.get('report', {}).get('ok') is not True or gate['report'].get('version') != VERSION:
            raise ValueError('A native gate failed or belongs to another version')
    for kind, name in ORDINARY_FILES.items():
        path = directory / name
        identity = report.get('artifacts', {}).get(kind, {})
        if (identity.get('filename') != name or identity.get('bytes') != path.stat().st_size
                or identity.get('sha256') != managed.digest(path)):
            raise ValueError('Ordinary runtime bytes differ from native evidence: ' + name)


def download_artifact(identifier, destination):
    with destination.open('wb') as stream:
        result = subprocess.run(['gh', 'api', f'repos/{REPOSITORY}/actions/artifacts/{identifier}/zip'],
                                stdout=stream, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError('Artifact download failed; no final release was published')


def extract_named(archive, name, destination):
    with archive.open(managed._member(archive, name)) as source, destination.open('wb') as target:
        shutil.copyfileobj(source, target)


def windows_signatures(paths):
    request = ROOT / 'build/release-signature-targets.json'
    request.write_text(json.dumps({name: str(path) for name, path in paths.items()}), encoding='utf-8')
    command = '''$ErrorActionPreference='Stop'
$targets=Get-Content -LiteralPath $env:ANALIZER_RELEASE_SIGNATURES -Raw | ConvertFrom-Json
$result=[ordered]@{}
foreach ($entry in $targets.PSObject.Properties) {
  $signature=Get-AuthenticodeSignature -LiteralPath $entry.Value
  $result[$entry.Name]=[ordered]@{status=$signature.Status.ToString();
    signer_subject=$(if ($signature.SignerCertificate) {$signature.SignerCertificate.Subject} else {$null});
    signer_thumbprint=$(if ($signature.SignerCertificate) {$signature.SignerCertificate.Thumbprint} else {$null})}
}
$result | ConvertTo-Json -Depth 5 -Compress
'''
    result = subprocess.run(['pwsh', '-NoProfile', '-NonInteractive', '-Command', command],
        env={**os.environ, 'ANALIZER_RELEASE_SIGNATURES': str(request)},
        check=True, capture_output=True, text=True)
    signatures = json.loads(result.stdout)
    if set(signatures) != set(paths) or any(item.get('status') != 'NotSigned' for item in signatures.values()):
        raise ValueError('Unexpected signature state; review before publishing an unsigned-labelled build')
    return signatures


def release_details():
    basic = managed.gh_json('release', 'view', TAG, '--repo', REPOSITORY,
                            '--json', 'apiUrl,isDraft,targetCommitish')
    managed.assert_replaceable_draft(basic)
    identifier = basic['apiUrl'].rsplit('/', 1)[-1]
    if not identifier.isdigit():
        raise ValueError('Unexpected release API identity')
    actual = managed.gh_json('api', f'repos/{REPOSITORY}/releases/{identifier}')
    if actual.get('draft') is not True or actual.get('target_commitish') != SOURCE:
        raise ValueError('Refusing to modify a public or unrelated release')
    return {'isDraft': actual['draft'], 'targetCommitish': actual['target_commitish'],
            'assets': actual['assets']}


def main():
    if os.environ.get('GITHUB_REPOSITORY') != REPOSITORY or sys.platform != 'win32':
        raise RuntimeError('Use the dedicated repository Windows publication workflow')
    directory = ROOT / 'dist'
    directory.mkdir(exist_ok=True)
    build = ROOT / 'build'
    build.mkdir(exist_ok=True)
    get = lambda endpoint: managed.gh_json('api', f'repos/{REPOSITORY}/{endpoint}')
    managed.verify_origin(get(f'actions/runs/{managed.RUN_ID}'), get(f'actions/artifacts/{managed.ARTIFACT_ID}'))
    verify_ordinary_origin(get(f'actions/runs/{ORDINARY_RUN}'), get(f'actions/artifacts/{ORDINARY_ARTIFACT}'))
    outer = build / 'ordinary-artifact.zip'
    download_artifact(ORDINARY_ARTIFACT, outer)
    if outer.stat().st_size != ORDINARY_BYTES or managed.digest(outer) != ORDINARY_DIGEST:
        raise ValueError('Ordinary artifact download digest/size mismatch')
    evidence_path = directory / f'validation-v{VERSION}.json'
    with zipfile.ZipFile(outer) as archive:
        if archive.testzip() is not None:
            raise ValueError('Ordinary artifact CRC failed')
        for name in [*ORDINARY_FILES.values(), evidence_path.name]:
            extract_named(archive, name, directory / name)
    ordinary_report = json.loads(evidence_path.read_text(encoding='utf-8-sig'))
    equivalence = verify_source_equivalence(ordinary_report.get('source_commit'),
                                           lambda sha: get(f'git/commits/{sha}'))
    verify_ordinary_evidence(ordinary_report, directory,
                             compiled_source=equivalence['ordinary_compiled_source_commit'])
    original_ordinary = directory / f'ordinary-native-validation-v{VERSION}.json'
    shutil.copyfile(evidence_path, original_ordinary)
    outer_managed = build / 'managed-artifact.zip'
    download_artifact(managed.ARTIFACT_ID, outer_managed)
    package, managed_report = managed.extract_candidate(outer_managed, directory)
    managed_evidence = directory / f'managed-validation-v{VERSION}.json'
    managed_evidence.write_text(json.dumps(managed_report, indent=2) + '\n', encoding='utf-8')
    inspections = build / 'signature-inspection'
    inspections.mkdir(exist_ok=True)
    paths = {'standalone-onefile': directory / ORDINARY_FILES['standalone-onefile'],
             'installed-setup': directory / ORDINARY_FILES['installed-setup']}
    for kind, name in (('standalone-folder', ORDINARY_FILES['standalone-folder']),
                       ('managed-folder', package.name)):
        target = inspections / (kind + '.exe')
        with zipfile.ZipFile(directory / name) as archive:
            if archive.testzip() is not None:
                raise ValueError('Runtime ZIP CRC failed: ' + name)
            extract_named(archive, 'ApplianceSignalStudio.exe', target)
        paths[kind] = target
    signatures = windows_signatures(paths)
    signature_file = directory / f'windows-signatures-v{VERSION}.json'
    signature_file.write_text(json.dumps({'version': VERSION, 'source_commit': SOURCE,
        'platform': 'native Windows Get-AuthenticodeSignature', 'executables': signatures,
        'classification': 'UNSIGNED', 'checked_at_utc': datetime.now(timezone.utc).isoformat()}, indent=2) + '\n', encoding='utf-8')
    manual = directory / f'v{VERSION}.md'
    with zipfile.ZipFile(package) as archive:
        extract_named(archive, manual.name, manual)
    if manual.read_text(encoding='utf-8-sig') != (ROOT / 'manuals' / manual.name).read_text(encoding='utf-8-sig'):
        raise ValueError('Bundled manual differs from the release source')
    shutil.copyfile(ROOT / 'docs/MANAGED_DEPLOYMENT.md', directory / 'MANAGED_DEPLOYMENT.md')
    combined = copy.deepcopy(ordinary_report)
    combined['source_commit'] = SOURCE
    combined['ordinary_native_source_commit'] = ordinary_report['source_commit']
    combined['artifacts']['managed-folder'] = {'filename': package.name,
        'bytes': package.stat().st_size, 'sha256': managed.digest(package)}
    combined['managed_native_gate'] = managed_report
    combined['code_signing'] = {'classification': 'UNSIGNED', 'signature_report': signature_file.name}
    combined['release_promotion'] = {'ordinary_run': ORDINARY_RUN, 'managed_run': managed.RUN_ID,
        'source_equivalence': equivalence, 'original_ordinary_evidence': original_ordinary.name,
        'exact_tested_runtime_bytes_preserved': True,
        'user_startup_confirmation': 'User reports the managed package opens.',
        'promoted_at_utc': datetime.now(timezone.utc).isoformat()}
    evidence_path.write_text(json.dumps(combined, indent=2) + '\n', encoding='utf-8')
    subprocess.run([sys.executable, 'scripts/release_manifest.py'], cwd=ROOT, check=True)
    notes = build / 'release-2.5.3.md'
    text = release_notes(VERSION, manual.read_text(encoding='utf-8-sig'))
    text = text.replace('# Appliance Signal Studio 2.5.3\n', '# Appliance Signal Studio 2.5.3\n\n**Windows publisher signing: UNSIGNED.** No trusted publisher signature is claimed.\n\nFor corporate PCs, use **ApplianceSignalStudio_Managed.zip**. It is the exact native-tested package the user confirmed opens, with application data in the adjacent AnalyzerData folder and an explicit folder chooser when needed. Keep the complete extracted folder together. Managed mode disables plugins and self-updates.\n')
    text += ('\nThis promotes the previously tested runtime bytes without rebuilding them; the bundled managed guide retains its development-build wording. Native Windows verification passed 688 source tests (687 passed, one skipped), all ordinary installer/recording/update gates and two managed frozen GUI self-tests. Five manual platform checks and native interactive folder-picker testing remain unperformed.\n\nAll four application entrypoints were checked with Windows Authenticode and report NotSigned. A trusted signed build will require an authorized certificate/service and a separately versioned release; these published runtime files will not be replaced. SHA256SUMS.txt and validation-v2.5.3.json provide integrity/provenance evidence.\n')
    notes.write_text(text, encoding='utf-8')
    assets = [directory / name for name in [*ORDINARY_FILES.values(), package.name,
        'update.json', 'zip-update.json', 'installer-update.json', evidence_path.name,
        managed_evidence.name, original_ordinary.name, signature_file.name, manual.name, 'MANAGED_DEPLOYMENT.md']]
    sums = directory / 'SHA256SUMS.txt'
    sums.write_text(''.join(f'{managed.digest(path)}  {path.name}\n' for path in assets), encoding='utf-8')
    assets.append(sums)
    existing = subprocess.run(['gh', 'release', 'view', TAG, '--repo', REPOSITORY,
        '--json', 'isDraft,targetCommitish'], capture_output=True, text=True)
    if existing.returncode == 0:
        managed.assert_replaceable_draft(json.loads(existing.stdout))
    else:
        subprocess.run(['gh', 'release', 'create', TAG, '--repo', REPOSITORY, '--draft',
            '--target', SOURCE, '--title', 'Appliance Signal Studio 2.5.3', '--notes-file', str(notes)], check=True)
    pending = managed.candidate_uploads(release_details(), assets)
    if pending:
        subprocess.run(['gh', 'release', 'upload', TAG, '--repo', REPOSITORY, *map(str, pending)], check=True)
    if managed.candidate_uploads(release_details(), assets):
        raise ValueError('Not all final assets were uploaded and verified')
    subprocess.run(['gh', 'release', 'edit', TAG, '--repo', REPOSITORY, '--draft=false', '--latest'], check=True)
    result = managed.gh_json('release', 'view', TAG, '--repo', REPOSITORY,
        '--json', 'isDraft,isPrerelease,url,assets,targetCommitish')
    if result['isDraft'] or result['isPrerelease'] or result['targetCommitish'] != SOURCE:
        raise ValueError('Final release did not become public/final for the tested source')
    print(json.dumps({'published': True, 'version': VERSION, 'url': result['url'],
        'assets': len(result['assets']), 'code_signing': 'UNSIGNED', 'source_commit': SOURCE}))


if __name__ == '__main__':
    main()
