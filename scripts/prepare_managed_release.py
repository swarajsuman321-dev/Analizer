"""Stage an immutable, native-tested managed package in a DRAFT release.

This does not sign files, publish a release, change the latest ordinary update
feed or rebuild a previously tested runtime. Signing needs an authorized
publisher certificate/service and subsequent verification of the signed ZIP.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.check_managed_package import validate_archive

REPOSITORY = 'swarajsuman321-dev/Analizer'
TAG = 'managed-v2.5.3'
VERSION = '2.5.3'
DELIVERY = json.loads((ROOT / 'docs/validation/managed-v2.5.3-delivery.json').read_text(encoding='utf-8-sig'))
SOURCE = DELIVERY['source_commit']
RUN_ID = DELIVERY['workflow_run']
ARTIFACT_ID = DELIVERY['artifact_id']


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def gh_json(*arguments):
    result = subprocess.run(['gh', *arguments], check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def verify_origin(run, artifact):
    if (run.get('status'), run.get('conclusion'), run.get('head_sha')) != ('completed', 'success', SOURCE):
        raise ValueError('Managed native workflow must have succeeded for the exact tested source')
    if (artifact.get('id') != ARTIFACT_ID or artifact.get('expired') is not False
            or artifact.get('size_in_bytes') != DELIVERY['artifact_bytes']
            or artifact.get('digest') != 'sha256:' + DELIVERY['artifact_sha256']):
        raise ValueError('Artifact identity, availability, size or digest differs from the saved native delivery')
    origin = artifact.get('workflow_run', {})
    if origin.get('id') != RUN_ID or origin.get('head_sha') != SOURCE:
        raise ValueError('Artifact was produced by a different workflow/source')


def _member(archive, basename):
    matches = [name for name in archive.namelist() if name.rsplit('/', 1)[-1] == basename]
    if len(matches) != 1:
        raise ValueError('Expected one artifact member named ' + basename)
    return matches[0]


def extract_candidate(artifact_zip, output, *, expected_delivery=DELIVERY, expected_report=None):
    """Read only named members; never extract arbitrary artifact paths."""
    artifact_zip, output = Path(artifact_zip), Path(output)
    if (artifact_zip.stat().st_size != expected_delivery['artifact_bytes']
            or digest(artifact_zip) != expected_delivery['artifact_sha256']):
        raise ValueError('Downloaded artifact bytes do not match the saved delivery')
    if expected_report is None:
        expected_report = json.loads((ROOT / 'docs/validation/managed-v2.5.3-native.json').read_text(encoding='utf-8-sig'))
    with zipfile.ZipFile(artifact_zip) as archive:
        if archive.testzip() is not None:
            raise ValueError('Outer artifact CRC failed')
        report = json.loads(archive.read(_member(archive, 'managed-validation.json')).decode('utf-8-sig'))
        if report != expected_report or report.get('source_commit') != SOURCE or report.get('ok') is not True:
            raise ValueError('Actual native report differs from the verified source evidence')
        if report.get('version') != VERSION:
            raise ValueError('Managed runtime report has the wrong version')
        output.mkdir(parents=True, exist_ok=True)
        package = output / 'ApplianceSignalStudio_Managed.zip'
        with archive.open(_member(archive, package.name)) as source, package.open('wb') as target:
            shutil.copyfileobj(source, target)
    checked = validate_archive(package)
    if checked != expected_delivery['archive'] or report.get('archive') != checked:
        raise ValueError('Managed ZIP bytes/layout differ from the native-tested package')
    return package, report


def inspect_signature(package, output):
    """Ask Windows to check the original EXE without executing or changing it."""
    if sys.platform != 'win32':
        raise RuntimeError('Authenticode inspection must run on Windows')
    name = 'ApplianceSignalStudio/ApplianceSignalStudio.exe'
    executable = output / 'signature-inspection' / 'ApplianceSignalStudio.exe'
    executable.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(package) as archive, archive.open(name) as source, executable.open('wb') as target:
        shutil.copyfileobj(source, target)
    if digest(executable) != DELIVERY['runtime_files'][name]['sha256']:
        raise ValueError('Executable identity differs from the tested runtime')
    command = '''$ErrorActionPreference='Stop'
$signature = Get-AuthenticodeSignature -LiteralPath $env:ANALIZER_SIGNATURE_TARGET
[ordered]@{status=$signature.Status.ToString(); message=$signature.StatusMessage;
  signer_subject=$(if ($signature.SignerCertificate) {$signature.SignerCertificate.Subject} else {$null});
  signer_thumbprint=$(if ($signature.SignerCertificate) {$signature.SignerCertificate.Thumbprint} else {$null});
  timestamp_subject=$(if ($signature.TimeStamperCertificate) {$signature.TimeStamperCertificate.Subject} else {$null})
} | ConvertTo-Json -Compress
'''
    result = subprocess.run(['pwsh', '-NoProfile', '-NonInteractive', '-Command', command],
                            env={**os.environ, 'ANALIZER_SIGNATURE_TARGET': str(executable)},
                            check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def assert_replaceable_draft(release):
    if release.get('isDraft') is not True or release.get('targetCommitish') != SOURCE:
        raise ValueError('Refusing to replace a public release or a draft for another source')


def candidate_uploads(release, assets):
    assert_replaceable_draft(release)
    existing = {asset['name']: asset for asset in release.get('assets', [])}
    pending = []
    for path in assets:
        previous = existing.get(path.name)
        if previous is None:
            pending.append(path)
        elif (previous.get('size') != path.stat().st_size
              or previous.get('digest') != 'sha256:' + digest(path)):
            raise ValueError('Refusing to overwrite a different existing draft asset: ' + path.name)
    return pending


def create_draft(assets, notes):
    result = subprocess.run(['gh', 'release', 'view', TAG, '--repo', REPOSITORY,
                             '--json', 'isDraft,targetCommitish'], capture_output=True, text=True)
    if result.returncode == 0:
        assert_replaceable_draft(json.loads(result.stdout))
    else:
        # Creation fails safely if the failed read concealed an existing tag.
        subprocess.run(['gh', 'release', 'create', TAG, '--repo', REPOSITORY,
                        '--target', SOURCE, '--draft', '--title', 'Appliance Signal Studio 2.5.3 Managed — signing pending',
                        '--notes-file', str(notes)], check=True)
    current = gh_json('release', 'view', TAG, '--repo', REPOSITORY,
                      '--json', 'isDraft,targetCommitish,assets')
    pending = candidate_uploads(current, assets)
    if pending:
        subprocess.run(['gh', 'release', 'upload', TAG, '--repo', REPOSITORY,
                        *map(str, pending)], check=True)
    release = gh_json('release', 'view', TAG, '--repo', REPOSITORY,
                      '--json', 'isDraft,targetCommitish,url,assets')
    assert_replaceable_draft(release)
    expected = {path.name: path.stat().st_size for path in assets}
    actual = {asset['name']: asset['size'] for asset in release['assets']}
    if any(actual.get(name) != size for name, size in expected.items()):
        raise ValueError('Draft is missing an uploaded candidate asset')
    return release


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/managed-release-candidate')
    args = parser.parse_args()
    if os.environ.get('GITHUB_REPOSITORY') != REPOSITORY or sys.platform != 'win32':
        raise RuntimeError('Run this release staging job in the repository Windows workflow')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    run = gh_json('api', f'repos/{REPOSITORY}/actions/runs/{RUN_ID}')
    artifact = gh_json('api', f'repos/{REPOSITORY}/actions/artifacts/{ARTIFACT_ID}')
    verify_origin(run, artifact)
    outer = output / 'native-artifact.zip'
    with outer.open('wb') as target:
        result = subprocess.run(['gh', 'api', f'repos/{REPOSITORY}/actions/artifacts/{ARTIFACT_ID}/zip'],
                                stdout=target, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError('GitHub could not download the original artifact; no release was published')
    assets_directory = output / 'assets'
    package, native_report = extract_candidate(outer, assets_directory)
    signature = inspect_signature(package, output)
    native = assets_directory / f'managed-validation-v{VERSION}.json'
    native.write_text(json.dumps(native_report, indent=2) + '\n', encoding='utf-8')
    candidate = assets_directory / f'managed-candidate-v{VERSION}.json'
    candidate.write_text(json.dumps({'schema': 1, 'version': VERSION, 'source_commit': SOURCE,
        'native_workflow_run': RUN_ID, 'native_artifact_id': ARTIFACT_ID,
        'artifact_digest_verified': True, 'managed_zip': validate_archive(package),
        'authenticode': signature, 'signing_complete': False, 'release_published': False,
        'publisher_identity_verified': False,
        'user_startup_confirmation': 'User reports the managed app opens; this does not certify all corporate policies.',
        'prepared_at_utc': datetime.now(timezone.utc).isoformat()}, indent=2) + '\n', encoding='utf-8')
    manual = assets_directory / f'v{VERSION}.md'
    guide = assets_directory / 'MANAGED_DEPLOYMENT.md'
    shutil.copyfile(ROOT / f'manuals/v{VERSION}.md', manual)
    shutil.copyfile(ROOT / 'docs/MANAGED_DEPLOYMENT.md', guide)
    assets = [package, native, candidate, manual, guide]
    checksums = assets_directory / 'SHA256SUMS.txt'
    checksums.write_text(''.join(f'{digest(path)}  {path.name}\n' for path in assets), encoding='utf-8')
    assets.append(checksums)
    notes = output / 'release-notes.md'
    notes.write_text((ROOT / 'docs/MANAGED_RELEASE_2.5.3_DRAFT.md').read_text(encoding='utf-8'), encoding='utf-8')
    release = create_draft(assets, notes)
    print(json.dumps({'draft': True, 'url': release['url'], 'assets': len(assets),
                      'original_authenticode_status': signature['status'], 'source_commit': SOURCE}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
