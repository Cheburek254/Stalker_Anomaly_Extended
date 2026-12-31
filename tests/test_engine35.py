import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import test_front
import engine35 as mt


class EngineCheck(unittest.TestCase):
    def test_running_in_one_thread_does_not_pass(self):
        log = 'serial 1 4 3 1 100 1 1\n' + 'api 1 4 4 1 99 1 1\n'*16
        with self.assertRaises(ValueError):
            mt.parse(log+'combined 100 100\n')
        rows,ratio=mt.parse(log.replace('api 1 4 4 1','api 6 4 4 4')+'combined 100 329\n')
        self.assertEqual(len(rows),17)
        self.assertEqual(ratio,3.29)
        with self.assertRaises(ValueError):
            mt.parse(log.replace('api 1 4 4 1','api 6 4 4 4').replace('99 1 1','99 1 0')+'combined 100 329\n')

    def test_archive_uses_bytes_and_game_is_untouched(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            (root/'bin').mkdir()
            (root/'bin/a.dll').write_bytes(b'old')
            archive=root/'test.zip'
            with ZipFile(archive,'w') as z:
                z.writestr('bin/a.dll',b'new')
                z.writestr('bin/b.dll',b'data')
            self.assertEqual(mt.inventory(root,archive),[('bin/a.dll',False),('bin/b.dll',False)])
            self.assertEqual((root/'bin/a.dll').read_bytes(),b'old')
            with self.assertRaises(ValueError):
                mt.sources(archive)

    def test_flags_come_from_selected_copy(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            folder=root/'appdata/logs'
            folder.mkdir(parents=True)
            (folder/'xray_test.log').write_text('CPU cores/threads: 16/24\nModded Exes MT version 2026.12.26')
            (root/'appdata/user.ltx').write_text('mt_scheduler 1\nmt_ui 0\n')
            (root/'commandline.txt').write_text('-max-threads 1 -cpu_affinity -smap2048')
            info=mt.settings(root)
            self.assertEqual(info['cpu'],'16/24')
            self.assertEqual(info['flags']['mt_ui'],'0')
            self.assertEqual(info['switches'],['-max-threads 1','-cpu_affinity'])
