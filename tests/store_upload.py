"""Exercise the upload client against synthetic Chrome Web Store responses."""

from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import upload_store_release as store

TAG = 'v0.7.16'
PUBLISHED = '0.7.15'
VERSION = TAG[1:]


def status(**changes):
    return {
        'name': store.ITEM,
        'itemId': store.ITEM_ID,
        'publishedItemRevisionStatus': {
            'state': 'PUBLISHED',
            'distributionChannels': [{'crxVersion': PUBLISHED, 'deployPercentage': 100}],
        },
        **changes,
    }


def upload_result(state, **changes):
    return {'name': store.ITEM, 'itemId': store.ITEM_ID, 'uploadState': state, **changes}


class Response:
    def __init__(self, data, code=200):
        self.status = code
        self.data = data

    def read(self, limit):
        return json.dumps(self.data).encode()[:limit]


class StoreUploadTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.zip = self.directory / f'zendesk-helper-{VERSION}-store.zip'
        self.checksum = self.zip.with_suffix('.sha256')
        self.write_package(VERSION)
        connection = patch.object(store, 'HTTPSConnection')
        self.connection = connection.start().return_value
        self.addCleanup(connection.stop)
        self.stdout = io.StringIO()
        capture = redirect_stdout(self.stdout)
        capture.__enter__()
        self.addCleanup(capture.__exit__, None, None, None)
        self.client = store.StoreClient('mock-token')

    def write_package(self, manifest_version):
        with ZipFile(self.zip, 'w') as archive:
            archive.writestr('manifest.json', json.dumps({'version': manifest_version}))
        digest = hashlib.sha256(self.zip.read_bytes()).hexdigest()
        self.checksum.write_text(f'{digest}  {self.zip.name}\n')

    def run_upload(self, *responses, dashboard_clear=True):
        self.connection.getresponse.side_effect = responses
        return store.upload_verified(
            self.client, TAG, self.directory, PUBLISHED, dashboard_clear, sleep=lambda _: None,
        )

    def assert_requests(self, *methods):
        expected = [
            (method, f'/v2/{store.ITEM}:fetchStatus' if method == 'GET' else f'/upload/v2/{store.ITEM}:upload')
            for method in methods
        ]
        self.assertEqual([call.args for call in self.connection.request.call_args_list], expected)
        self.assertNotIn('mock-token', self.stdout.getvalue())

    def test_sends_exact_zip_once_and_checks_synchronous_version(self):
        sent = []

        def capture_request(method, path, body, headers):
            if method == 'POST':
                sent.append(body.read())
                self.assertEqual(headers['Content-Length'], str(len(sent[-1])))
                self.assertEqual(headers['Content-Type'], 'application/zip')

        self.connection.request.side_effect = capture_request
        result = self.run_upload(Response(status()), Response(upload_result('SUCCEEDED', crxVersion=VERSION)))
        self.assertIn(f'accepted {VERSION}', result)
        self.assertEqual(sent, [self.zip.read_bytes()])
        self.assert_requests('GET', 'POST')

    def test_unconfirmed_dashboard_and_bad_packages_stop_before_network(self):
        with self.assertRaisesRegex(store.StoreError, 'no draft to preserve'):
            self.run_upload(dashboard_clear=False)
        self.checksum.write_text('bad checksum')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.run_upload()
        self.write_package('0.7.17')
        with self.assertRaisesRegex(ValueError, 'Store ZIP manifest'):
            self.run_upload()
        self.assert_requests()

    def test_unsafe_status_never_uploads(self):
        for changes in (
            {'submittedItemRevisionStatus': {'state': 'PENDING_REVIEW'}},
            {'submittedItemRevisionStatus': {'state': 'STAGED'}},
            {'publishedItemRevisionStatus': None},
            {'lastAsyncUploadState': 'IN_PROGRESS'},
            {'lastAsyncUploadState': 'UNRECOGNIZED'},
            {'warned': True},
            {'takenDown': True},
            {'itemId': 'different-item'},
            {'name': 'different-publisher'},
            {'publishedItemRevisionStatus': {
                'state': 'PUBLISHED', 'distributionChannels': [{'crxVersion': VERSION}],
            }},
            {'publishedItemRevisionStatus': {
                'state': 'PUBLISHED', 'distributionChannels': [
                    {'crxVersion': PUBLISHED}, {'crxVersion': VERSION},
                ],
            }},
        ):
            with self.subTest(changes=changes):
                self.connection.reset_mock()
                with self.assertRaises(store.StoreError):
                    self.run_upload(Response(status(**changes)))
                self.assert_requests('GET')

    def test_async_success_requires_dashboard_version_check(self):
        result = self.run_upload(
            Response(status(lastAsyncUploadState='SUCCEEDED')), Response(upload_result('IN_PROGRESS')),
            Response(status(lastAsyncUploadState='IN_PROGRESS')), Response(status(lastAsyncUploadState='SUCCEEDED')),
        )
        self.assertIn('Verify the exact draft version', result)
        self.assert_requests('GET', 'POST', 'GET', 'GET')

    def test_stale_async_success_is_inconclusive(self):
        stale = Response(status(lastAsyncUploadState='SUCCEEDED'))
        with self.assertRaisesRegex(store.StoreError, 'inconclusive'):
            self.run_upload(stale, Response(upload_result('IN_PROGRESS')), *[stale] * len(store.POLL_DELAYS))
        self.assert_requests('GET', 'POST', *['GET'] * len(store.POLL_DELAYS))

    def test_rejected_upload_stops(self):
        with self.assertRaisesRegex(store.StoreError, 'rejected'):
            self.run_upload(Response(status()), Response(upload_result('FAILED')))
        self.assert_requests('GET', 'POST')

    def test_timeout_unknown_response_and_redirect_never_resend_zip(self):
        for reply in (
            TimeoutError(),
            Response(upload_result('SUCCEEDED', crxVersion=PUBLISHED)),
            Response(upload_result('SUCCEEDED', crxVersion=VERSION, itemId='other-item')),
            Response({}, code=307),
        ):
            with self.subTest(reply=reply):
                self.connection.reset_mock()
                with self.assertRaisesRegex(store.StoreError, 'outcome uncertain'):
                    self.run_upload(Response(status()), reply, Response(status(lastAsyncUploadState='SUCCEEDED')))
                self.assert_requests('GET', 'POST', 'GET')

    def test_access_check_uses_only_get(self):
        self.connection.getresponse.side_effect = [Response(status())]
        with patch.object(sys, 'argv', ['upload_store_release.py', '--check-access']), patch.dict(
            store.os.environ, {'CWS_ACCESS_TOKEN': 'mock-token'},
        ):
            self.assertEqual(store.main(), 0)
        self.assertIn('Read-only status request', self.stdout.getvalue())
        self.assert_requests('GET')


if __name__ == '__main__':
    unittest.main()
