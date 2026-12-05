"""Only the requested, reviewed version may become public release notes."""
import importlib.util
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location('release_notes', SCRIPTS / 'build_release_notes.py')
notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notes)


class ReleaseNotesTests(unittest.TestCase):
    def test_other_versions_and_unreleased_stay_out(self):
        source = '# Changes\n\n## Unreleased\n\n- Not shipped.\n\n## 1.2.3 - 2026-11-12\n\n- Fixed draft recovery.\n\n## 1.2.2\n\n- Older fix.\n'
        self.assertEqual(notes.entry_for_version(source, '1.2.3'), '- Fixed draft recovery.')

    def test_missing_duplicate_and_empty_entry_fail(self):
        for source in ['## Unreleased\n\n- Work in progress.',
                       '## 1.2.3\n\n- First.\n\n## 1.2.3\n\n- Duplicate.',
                       '## 1.2.3\n\n']:
            with self.subTest(source=source), self.assertRaises(ValueError):
                notes.entry_for_version(source, '1.2.3')

    def test_store_description_is_the_same_across_tags(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'CHANGELOG.md').write_text(
                '## 1.2.4\n\n- Newer update.\n\n## 1.2.3\n\n- Older update.\n'
            )
            (root / 'CHROMEWEBSTORE.md').write_text(
                '## Detailed description\n\nStanding copy.\n\n## Developer information\n'
            )
            with patch.object(notes, 'ROOT', root), patch.object(notes, 'release_version', lambda tag: tag[1:]):
                for tag, update in [('v1.2.3', 'Older update.'), ('v1.2.4', 'Newer update.')]:
                    with self.subTest(tag=tag):
                        output = root / tag
                        notes.build(tag, output)
                        self.assertEqual((output / 'store-description.txt').read_text(), 'Standing copy.\n')
                        self.assertTrue((output / 'release-notes.md').read_text().startswith(f'- {update}\n'))
                        self.assertFalse((output / 'store-update-notes.txt').exists())


if __name__ == '__main__':
    unittest.main()
