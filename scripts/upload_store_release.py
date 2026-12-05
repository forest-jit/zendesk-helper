#!/usr/bin/env python3
"""Upload a verified Store ZIP to the existing item and report its draft status."""

import argparse
from http.client import HTTPException, HTTPSConnection
import json
import os
from pathlib import Path
import re
import time
from zipfile import BadZipFile

from check_release_version import validate_tag
from prepare_store_release import verify_package

PUBLISHER_ID = '5b7649a9-a4f0-44ce-acc9-f9f0d4d8d6ff'
ITEM_ID = 'bbhdbfdfidlfihbbohohdndpppibgogf'
ITEM = f'publishers/{PUBLISHER_ID}/items/{ITEM_ID}'
DASHBOARD = f'https://chrome.google.com/webstore/devconsole/{PUBLISHER_ID}/{ITEM_ID}/edit/status'
POLL_DELAYS = (2, 4, 8, 16, 20)


class StoreError(Exception):
    """A safe-to-display stop reason."""


class StoreClient:
    def __init__(self, token):
        if not token:
            raise StoreError('Missing Chrome Web Store access token.')
        self.token = token

    def fetch_status(self):
        return self._request('GET', f'/v2/{ITEM}:fetchStatus')

    def upload(self, package):
        with package.open('rb') as source:
            return self._request('POST', f'/upload/v2/{ITEM}:upload', source)

    def _request(self, method, path, source=None):
        headers = {'Authorization': f'Bearer {self.token}', 'Accept': 'application/json'}
        if source is not None:
            headers['Content-Type'] = 'application/zip'
            headers['Content-Length'] = str(os.fstat(source.fileno()).st_size)
        # A fixed HTTPS host and a single request prevent redirects and implicit retries.
        connection = HTTPSConnection('chromewebstore.googleapis.com', timeout=20)
        try:
            connection.request(method, path, body=source, headers=headers)
            response = connection.getresponse()
            if not 200 <= response.status < 300:
                raise StoreError(f'Chrome Web Store returned HTTP {response.status}.')
            payload = json.loads(response.read(65536))
        except (OSError, HTTPException, ValueError) as error:
            raise StoreError('Chrome Web Store request failed or returned invalid JSON.') from error
        finally:
            connection.close()
        if not isinstance(payload, dict) or payload.get('name') != ITEM or payload.get('itemId') != ITEM_ID:
            raise StoreError('Chrome Web Store response did not identify the configured item.')
        return payload


def version_numbers(version):
    if not isinstance(version, str) or not re.fullmatch(r'[0-9]{1,5}(?:\.[0-9]{1,5}){0,3}', version):
        raise StoreError('Chrome Web Store version could not be compared.')
    parts = tuple(map(int, version.split('.')))
    return parts + (0,) * (4 - len(parts))


def async_state(status):
    state = status.get('lastAsyncUploadState')
    if state not in (None, 'NOT_FOUND', 'IN_PROGRESS', 'SUCCEEDED', 'FAILED'):
        raise StoreError('Chrome Web Store reported an unknown async upload state.')
    return state


def check_preflight(status, version, expected_published):
    if 'submittedItemRevisionStatus' in status:
        raise StoreError('A submitted revision exists. Check the dashboard.')
    if status.get('takenDown', False) is not False or status.get('warned', False) is not False:
        raise StoreError('The item has a Store policy warning or takedown. Check the dashboard.')
    if async_state(status) == 'IN_PROGRESS':
        raise StoreError('A Store package upload is already in progress.')
    published = status.get('publishedItemRevisionStatus')
    if not isinstance(published, dict) or published.get('state') != 'PUBLISHED':
        raise StoreError('Expected an existing public revision. Check the dashboard.')
    channels = published.get('distributionChannels')
    if not isinstance(channels, list) or not channels or not all(isinstance(channel, dict) for channel in channels):
        raise StoreError('Chrome Web Store did not report the published package versions.')
    versions = [version_numbers(channel.get('crxVersion')) for channel in channels]
    if version_numbers(expected_published) not in versions:
        raise StoreError('The published version changed since the dashboard check.')
    if version_numbers(version) <= max(versions):
        raise StoreError('The requested version must be newer than all published versions.')


def inspect_after_uncertain_upload(client):
    try:
        state = async_state(client.fetch_status())
    except StoreError:
        state = 'unavailable'
    return (
        f'Upload outcome uncertain. Last async state: {state or "absent"}. '
        'Check the dashboard draft before a new dispatch.'
    )


def upload_verified(client, tag, directory, expected_published, dashboard_clear, sleep=time.sleep):
    if not dashboard_clear:
        raise StoreError('Confirm the dashboard has no draft to preserve before uploading.')
    version = validate_tag(tag, {})
    package, digest = verify_package(directory, tag)
    print(f'- Requested version: {version}\n- Store ZIP SHA-256: `{digest}`', flush=True)
    before = client.fetch_status()
    check_preflight(before, version, expected_published)
    try:
        result = client.upload(package)
    except (StoreError, OSError) as error:
        raise StoreError(f'{error} {inspect_after_uncertain_upload(client)}') from error
    state = result.get('uploadState')
    if state == 'SUCCEEDED' and result.get('crxVersion') == version:
        return f'Store API accepted {version}. Verify the draft in the dashboard.'
    if state == 'FAILED':
        raise StoreError('Chrome Web Store rejected the package. Check the dashboard before dispatching again.')
    if state != 'IN_PROGRESS':
        raise StoreError(inspect_after_uncertain_upload(client))

    # An item-wide terminal state seen before this request may belong to an older upload.
    previous_state = async_state(before)
    saw_progress = False
    for delay in POLL_DELAYS:
        sleep(delay)
        try:
            state = async_state(client.fetch_status())
        except StoreError as error:
            raise StoreError(
                'Upload started, but status could not be confirmed. Check the dashboard before a new dispatch.'
            ) from error
        if state == 'IN_PROGRESS':
            saw_progress = True
        elif state == 'SUCCEEDED' and (saw_progress or previous_state != state):
            return 'Async processing reported success. Verify the exact draft version in the dashboard.'
        elif state == 'FAILED' and (saw_progress or previous_state != state):
            raise StoreError('Async upload reported failure. Check the dashboard before dispatching again.')
    raise StoreError('Upload completion was inconclusive. Check the dashboard before a new dispatch.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-access', action='store_true')
    parser.add_argument('--tag')
    parser.add_argument('--package-dir', type=Path)
    parser.add_argument('--expected-published')
    parser.add_argument('--dashboard-clear', action='store_true')
    args = parser.parse_args()
    print(f'- [Chrome Web Store Developer Dashboard]({DASHBOARD})', flush=True)
    try:
        client = StoreClient(os.environ.get('CWS_ACCESS_TOKEN'))
        if args.check_access:
            client.fetch_status()
            result = 'Read-only status request verified access to the configured Store item.'
        else:
            if not (args.tag and args.package_dir and args.expected_published):
                raise StoreError('Upload requires a tag, package directory, and dashboard published version.')
            result = upload_verified(client, args.tag, args.package_dir, args.expected_published, args.dashboard_clear)
    except (StoreError, ValueError, OSError, BadZipFile, KeyError) as error:
        print(f'- Stopped: {error}')
        return 1
    print(f'- Result: {result}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
