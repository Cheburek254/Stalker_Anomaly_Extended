from pathlib import Path
import tempfile
import unittest
import subprocess
import sys
import zipfile
import json

ROOT = Path(__file__).resolve().parents[1]

class Package(unittest.TestCase):
    def test_local_copy_and_archive(self):
        subprocess.run([sys.executable, ROOT/'tools/check.py', '--package'], check=True)
        version = json.loads((ROOT/'data/dependencies.json').read_text('utf8'))['prototype']
        with tempfile.TemporaryDirectory() as work:
            mo = Path(work).resolve()
            for name in ['portable.txt', 'ModOrganizer.exe']:
                (mo/name).touch()
            subprocess.run([sys.executable, ROOT/'tools/deploy.py', mo], check=True)
            dest = mo/'mods/Living Zone'
            with zipfile.ZipFile(ROOT/f'build/LivingZone-{version}-MO2.zip') as archive:
                self.assertIsNone(archive.testzip())
                self.assertIn('gamedata/configs/text/rus/st_lz_finance.xml', archive.namelist())
                self.assertEqual(set(archive.namelist()),
                                 {p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file()})
                for name in archive.namelist():
                    self.assertEqual(archive.read(name), (dest/name).read_bytes())
                    self.assertEqual(archive.read(name), (ROOT/'mod'/name).read_bytes())
