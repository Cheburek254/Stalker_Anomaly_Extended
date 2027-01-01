import os
from pathlib import Path
import tempfile
import unittest
import zipfile

import test_front
import release35 as release
import campaign


class Release(unittest.TestCase):
    def setUp(self):
        self.payload = {p.relative_to(release.MOD).as_posix():release.canonical(p) for p in release.files()}

    def test_reject_tampering_and_unexpected_files(self):
        with tempfile.TemporaryDirectory() as d:
            archive = Path(d)/'profile.zip'
            for mode in ('valid','changed','extra','missing'):
                entries = self.payload.copy()
                path = next(iter(entries))
                if mode == 'changed':
                    entries[path] += b'-- changed'
                if mode == 'missing':
                    del entries[path]
                if mode == 'extra':
                    entries['bin/alien.dll'] = b'fake'
                with zipfile.ZipFile(archive,'w') as z:
                    for name, buf in entries.items():
                        z.writestr(name,buf)
                if mode == 'valid':
                    self.assertEqual(self.payload, release.verify(archive))
                else:
                    with self.assertRaises(ValueError):
                        release.verify(archive)

    @unittest.skipUnless(os.getenv('LZ_GAME'), 'needs local task_manager')
    def test_resume_real_scripts_across_vm(self):
        root = Path(os.environ['LZ_GAME'])
        code = release.scripts(self.payload)
        for side in ('stalker', 'monolith'):
            days = campaign.schedule([7450, 6700, 8100], 3.5, 2026)
            args = code, release.callback(root), side, 2026, days, 9500, True
            continuous = release.run(*args)
            self.assertEqual(continuous, release.run(*args, resume=True))
            self.assertEqual(147, continuous['tasks'])
            self.assertEqual(0, continuous['remaining'])
            self.assertGreaterEqual(continuous['warnings'], 2)
            self.assertGreaterEqual(continuous['hunts'], 1)
            self.assertEqual(1, continuous['water'])
