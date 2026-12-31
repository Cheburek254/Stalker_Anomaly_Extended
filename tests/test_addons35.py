import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import test_front
import addons35 as mods


class Addons(unittest.TestCase):
    def test_docs_and_explicit_order(self):
        rows=mods.load()
        self.assertEqual(len([r for r in rows if r['phase']=='A']),6)
        doc,page=mods.render(rows)
        self.assertEqual(doc,mods.DOC.read_text('utf8'))
        self.assertEqual(page.count('<article>'),len(rows))
        self.assertTrue(all(r['url'] in doc for r in rows))
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/'addons.json'
            path.write_text(json.dumps(list(reversed(rows))))
            with self.assertRaises(ValueError):
                mods.load(path)

    def test_zip_and_directory_conflicts(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            folder=root/'gamedata/scripts'
            folder.mkdir(parents=True)
            (folder/'actor_effects.script').write_bytes(b'')
            package=root/'pack.zip'
            with ZipFile(package,'w') as z:
                z.writestr('folder/GAMEDATA/scripts/Actor_EFFECTS.script',b'')
                z.writestr('gamedata/scripts/lz_core.script',b'')
                z.writestr('../bin/binary.dll',b'')
            rows=mods.scan([folder.parent,package])
            self.assertEqual(len(rows),4)
            self.assertIn('слоем 1',rows[1][3])
            self.assertIn('Заменяет',rows[2][3])
            self.assertIn('Бинарный',rows[3][3])
            self.assertFalse((root/'bin').exists())
