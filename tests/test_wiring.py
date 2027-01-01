import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import check
import wiring35
import payload


class Wiring(unittest.TestCase):
    def setUp(self):
        self.code={p.stem:payload.content(p) for p in payload.files() if p.suffix=='.script'}
        self.modules=check.load()

    def test_map_covers_every_script(self):
        rows,roots,links=wiring35.scan(self.code,self.modules)
        self.assertEqual(len(rows),len(self.code))
        self.assertGreater(roots,20)
        self.assertGreater(links,200)

    def test_missing_and_broken_symbols(self):
        src=b'-- lz_none.fake()\nlocal a="lz_other.name"\nfunction probe() return self.lz_layout.text end\n'
        self.assertFalse(wiring35.refs(src.decode()))
        self.code["lz_core"]+=b'\nfunction error_fixture()return lz_wallet.absent_function()end'
        with self.assertRaisesRegex(ValueError,'absent_function'):
            wiring35.scan(self.code,self.modules)
        del self.code["lz_wallet"]
        with self.assertRaisesRegex(ValueError,'Update module map'):
            wiring35.scan(self.code,self.modules)
