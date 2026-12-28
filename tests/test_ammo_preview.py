from pathlib import Path
import os
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import ammo_lab as lab

class Balance(unittest.TestCase):
    def setUp(self):
        self.vm,self.model=lab.engine()

    def test_ammo_tradeoff(self):
        score=self.model.score
        self.assertGreater(score('lz_545_hp',0),score('lz_545_ppbs',0))
        self.assertGreater(score('lz_545_ppbs',6),score('ammo_5.45x39_fmj',6))
        self.assertGreater(score('lz_545_bs',4),score('lz_545_ppbs',4))
        self.assertLess(score('lz_545_hp',6),score('ammo_5.45x39_ap',6))
        self.assertIsNone(score('ammo_gauss',4))
        self.assertIsNone(score('missing',0))
        self.assertIsNone(score('lz_545_bs',7))

    def test_monotonic_and_bounded(self):
        for k,r in self.model.profiles.items():
            if r.family=='special':
                continue
            values=[self.model.score(k,n) for n in range(7)]
            self.assertEqual(values[0],r.power)
            self.assertEqual(values,sorted(values,reverse=True),k)
            self.assertTrue(all(0<x<=100 for x in values))
            self.assertIn(r.tier,range(1,6))

    def test_no_duplicates_or_special_conversion(self):
        def extra(*ids):
            return [r.key for r in self.model.options(self.vm.table_from(ids)).values()]
        a=extra('ammo_5.45x39_fmj','ammo_5.45x39_fmj_bad','ammo_5.45x39_ep_verybad')
        self.assertEqual(len(a),len(set(a)))
        self.assertIn('lz_545_bs',a)
        self.assertNotIn('lz_556_995',a)
        self.assertEqual(extra('ammo_pkm_100','ammo_7.62x54_ap'),[])
        self.assertEqual(extra('ammo_12x76_bull'),[])
        self.assertEqual(extra('ammo_7.62x54_7h1'),[])
        self.assertEqual(extra('ammo_m209'),[])

@unittest.skipUnless(os.getenv('LZ_GAME'),'needs extracted Anomaly configs')
class Coverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=lab.scan(Path(os.environ['LZ_GAME']))

    def test_entire_roster(self):
        d=self.data
        self.assertEqual(d['counts']['weapons'],533)
        self.assertEqual(d['counts']['upgrades'],26)
        used=set()
        for w in d['guns'].values():
            used.update(w['base']+w['extra'])
            self.assertTrue(w['original'])
            self.assertTrue(all(not d['profiles'][k]['native'] for k in w['extra']))
            self.assertTrue(all(d['profiles'][k]['native'] for k in w['base']))
        self.assertEqual(used,set(d['profiles']))
        self.assertNotIn('wpn_knife',d['guns'])
        self.assertNotIn('/*DATA*/',lab.render(d))

    def test_conversion_and_local_aliases(self):
        d=self.data
        self.assertIn('lz_545_bs',d['guns']['wpn_ak74']['extra'])
        conversion=d['upgrades']['up_sect_fifthc_ak74']
        self.assertIn('lz_556_995',conversion['extra'])
        self.assertNotIn('lz_545_bs',conversion['extra'])
        self.assertEqual(d['profiles']['ammo_magnum_300']['family'],'338')
        self.assertEqual(d['profiles']['ammo_9x19_pbp']['name'],'JHP')
        self.assertEqual(d['profiles']['lz_919_pbp']['name'],'PBP')
        self.assertEqual(d['profiles']['ammo_9x39_pab9']['name'],'SP-5')
        self.assertEqual(d['profiles']['ammo_5.45x39_ap']['vanilla']['k_ap'],'0.6')
        self.assertEqual(d['warnings']['wpn_saiga12s'],['ammo_vog-25_verybadp'])
