#!/usr/bin/env python3
"""Fetch and verify an exact tagged Store ZIP for the release handoff.

Reads GitHub Actions artifacts. It does not write to the Chrome Web Store.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from check_release_version import validate_tag

REPOSITORY = 'forest-jit/zendesk-helper'


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def tagged_commit(tag):
    ref = f'refs/tags/{tag}'
    output = command('git', 'ls-remote', f'https://github.com/{REPOSITORY}.git', ref, f'{ref}^{{}}')
    refs = {name: sha for sha, name in (line.split() for line in output.splitlines())}
    commit = refs.get(f'{ref}^{{}}', refs.get(ref, ''))
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError(f'No exact GitHub tag found for {tag}.')
    return commit


def tagged_run(tag, commit):
    output = command(
        'gh', 'run', 'list', '--repo', REPOSITORY, '--workflow', 'release.yml',
        '--branch', tag, '--commit', commit, '--event', 'push', '--status', 'success', '--limit', '2',
        '--json', 'databaseId,url,headBranch,headSha,event,conclusion',
    )
    runs = json.loads(output)
    if len(runs) != 1:
        raise ValueError(f'Expected one successful tagged build for {tag} at {commit}. Found {len(runs)}.')
    run = runs[0]
    if (run['headBranch'], run['headSha'], run['event'], run['conclusion']) != (tag, commit, 'push', 'success'):
        raise ValueError('The release run does not match the exact tag and commit.')
    return run


def verify_package(directory, tag):
    version = validate_tag(tag, {})
    package = directory / f'zendesk-helper-{version}-store.zip'
    checksum = package.with_suffix('.sha256')
    sha256 = hashlib.sha256()
    with package.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            sha256.update(block)
    digest = sha256.hexdigest()
    if checksum.read_text().split() != [digest, package.name]:
        raise ValueError(f'{package.name} failed its SHA-256 check.')
    with ZipFile(package) as archive:
        if archive.namelist().count('manifest.json') != 1:
            raise ValueError('The Store ZIP must contain exactly one root manifest.json.')
        validate_tag(tag, {'Store ZIP manifest.json': json.loads(archive.read('manifest.json'))['version']})
    return package, digest


def prepare(tag, output):
    version = validate_tag(tag, {})
    if output.exists():
        raise ValueError('Use a new output directory.')
    commit = tagged_commit(tag)
    run = tagged_run(tag, commit)
    with TemporaryDirectory() as folder:
        command('gh', 'run', 'download', str(run['databaseId']), '--repo', REPOSITORY,
                '--name', 'extension-release', '--dir', folder)
        package, digest = verify_package(Path(folder), tag)
        if tagged_commit(tag) != commit:
            raise ValueError('The remote tag changed during download.')
        output.mkdir()
        shutil.copyfile(package, output / package.name)
        shutil.copyfile(package.with_suffix('.sha256'), output / package.with_suffix('.sha256').name)
    return {
        'version': version, 'commit': commit, 'sha256': digest,
        'package': str(output / package.name), 'run': run['url'],
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tag')
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(args.tag, args.output_dir.resolve()), indent=2))
    except (OSError, ValueError, BadZipFile, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'{error}\n')
