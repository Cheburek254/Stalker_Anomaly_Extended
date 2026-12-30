from pathlib import Path
import os
import re
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import ballistics as b
import scenarios
import payload


class Formula(unittest.TestCase):
    def test_native_boundaries(self):
        _,m=b.ammo_lab.engine()
        self.assertEqual(m.hide(.9,0,.1),.1)
        self.assertEqual(m.hide(.3,.3,.2),.2)
        self.assertAlmostEqual(m.hide(.6,.15,.4),.75)
        self.assertEqual(m.armor(.05,0,.75,.2,1),1)
        self.assertEqual(m.armor(.42,.42,.75,.2,1),.2)
        self.assertEqual(m.armor(.28,.42,.75,.2,0),1)
        self.assertAlmostEqual(m.armor(.42,.42,.75,.2,.5),2/3)

    def test_inventory_pgup(self):
        vm=scenarios.engine('lz_fittings','lz_bench','lz_protection')
        vm.execute("""
        db={actor={}}
        DIK_keys={DIK_PRIOR=3}
        ui_events={WINDOW_KEY_RELEASED=7}
        local record={lz_protection_tier=5,lz_protection_body=.42,lz_protection_head=.28}
        ini_sys={r_float_ex=function(_,s,k) if s=='exo_outfit' then return record[k] end end}
        game={translate_string=tostring}
        actor_menu={set_msg=function(_,s) msg=s end}
        local obj={section=function()return 'exo_outfit' end,condition=function()return .5 end}
        local bag,equipped
        local ui={mode='inventory',OnKeyboard=function()return 'stock' end,CC={
            actor_bag={GetCell_Focused=function()return nil,nil,bag end},
            actor_equ={GetCell_Focused=function()return nil,nil,equipped end}}}
        ui_inventory={UIInventory=ui}
        lz_bench.install()
        assert(ui:OnKeyboard(3,7)=='stock')
        bag={section=function()return 'medkit' end}
        assert(ui:OnKeyboard(3,7)=='stock')
        bag=obj
        assert(ui:OnKeyboard(3,7)==true and msg:find(' V ') and msg:find('42.0 > 21.0',1,true))
        bag=nil
        equipped=obj
        assert(ui:OnKeyboard(3,7)==true and msg:find('28.0 > 14.0',1,true))
        assert(ui:OnKeyboard(3,0)=='stock')
        ui.mode='trade'
        assert(ui:OnKeyboard(3,7)=='stock')
        """)


@unittest.skipUnless(os.getenv('LZ_GAME'),'needs extracted Anomaly configs')
class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        game=Path(os.environ['LZ_GAME'])
        cls.files,cls.data=b.protections(game)
        b.ammo(game,cls.data)
        cls.vm,cls.model=b.ammo_lab.engine()
        root=game/'configs'
        cls.stock={}
        for path in [root/'creatures/damages.ltx',*sorted((root/'creatures').glob('m_*.ltx')),
                     *sorted((root/'items/outfits').glob('*.ltx'))]:
            cls.stock.update(b.parse(path))
        raw=cls.files['mod_system_lz_protection.ltx'].decode('ascii')
        cls.merged={k:v.copy() for k,v in cls.stock.items()}
        for chunk in raw.split('\n\n')[1:]:
            head,*lines=chunk.splitlines()
            name=head.split('[')[1].split(']')[0]
            if head.startswith('!'):
                row=cls.merged[name]
            else:
                assert name not in cls.merged,name
                parents=head.partition(':')[2].split(':') if ':' in head else []
                assert all(k in cls.merged for k in parents)
                row=cls.merged[name]={'_parents':parents}
            row.update(dict(l.split(' = ',1) for l in lines))

    def test_production_files(self):
        for file,expected in self.files.items():
            f=b.CFG/file
            self.assertIn(f,payload.files())
            self.assertEqual(f.read_bytes().replace(b'\r\n',b'\n'),expected)
        self.assertNotIn('/*DATA*/',b.render(self.data))
        self.assertNotIn('RegisterScriptCallback',(scenarios.SCRIPTS/'lz_protection.script').read_text('cp1251'))

    def test_resolved_profiles(self):
        def get(sec,key):return b.lookup(self.merged,sec,key)
        for group in ('suits','npc'):
            for k,t in self.data[group].items():
                actor=group=='suits'
                sec=get(k,'bones_koeff_protection') if actor else k
                if actor:
                    self.assertEqual(float(get(get(k,'immunities_sect'),'fire_wound_immunity')),t['wear'],k)
                    self.assertEqual(int(get(k,'lz_protection_tier')),t['tier'],k)
                self.assertEqual(float(get(sec,'ap_scale') or 1),t['scale'],k)
                self.assertEqual(float(get(k,'hit_fraction_actor' if actor else 'hit_fraction_npc') or .1),t['floor'],k)
                for zone,bone in b.ZONES.items():
                    raw=get(sec,bone) or get(sec,'default') or '1,0'
                    self.assertEqual(float(raw.split(',')[1]),t['zones'][zone],(k,sec,zone))
        for k,t in self.data['monsters'].items():
            sec=get(k,'protections_sect')
            self.assertEqual(float(get(sec,'skin_armor') or 0),t['skin'],k)
            self.assertEqual(float(get(sec,'hit_fraction_monster') or .1),t['floor'],k)
            self.assertEqual(float(get(get(k,'immunities_sect'),'fire_wound_immunity')),t['immunity'],k)
        for k in self.stock:
            if re.search('arena|fake|phantom|ghost',k):
                for f in ('protections_sect','immunities_sect'):
                    self.assertEqual(get(k,f),b.lookup(self.stock,k,f),k)

    def test_reference_response_preserved(self):
        targets=self.data['monsters']
        self.assertEqual(len(targets),217)
        self.assertEqual({t['group'] for t in targets.values()},set(b.HIDES))
        for k,t in targets.items():
            actual=t['immunity']*self.model.hide(.34,t['skin'],t['floor'])
            old=t['oldImmunity']*self.model.hide(.34,t['oldSkin'],t['oldFloor'])
            self.assertAlmostEqual(actual,old,delta=.000001,msg=k)
            self.assertGreater(actual,0)
            for r in self.data['rounds'].values():
                self.assertTrue(0<self.model.hide(r['ap'],t['skin'],t['floor'])<=1)

    def test_relative_choices(self):
        ammo=[self.data['rounds'][key] for key in self.data['guns']['wpn_ak74']]
        for sec,expected in [('dog_normal','HP'),('bloodsucker_normal','HP'),('snork_normal','HP'),
                             ('chimera_normal','SP'),('flesh_01a_normal','SP'),('boar_normal','FMJ'),
                             ('gigant_normal','7N40')]:
            t=self.data['monsters'][sec]
            def score(r):return r['power']*self.model.hide(r['ap'],t['skin'],t['floor'])
            self.assertEqual(max(ammo,key=score)['name'],expected,sec)
            if sec=='gigant_normal':
                self.assertEqual(max(ammo,key=lambda r:score(r)/r['price'])['name'],'PS')
        for level,winner in enumerate(['HP','PP','7N40','BS','BS','PPBS / Igolnik','PPBS / Igolnik']):
            c=self.data['classes'][level]
            self.assertEqual(max(ammo,key=lambda r:r['power']*self.model.armor(r['ap'],*c,1))['name'],winner)

    def test_equipment(self):
        suits=self.data['suits']
        self.assertEqual(len(self.data['npc']),105)
        self.assertEqual(len(suits),182)
        self.assertEqual(sum(t['helmet'] for t in suits.values()),21)
        self.assertEqual(suits['helm_battle']['zones']['chest'],0)
        self.assertEqual(suits['stalker_outfit']['zones']['head'],0)
        self.assertEqual(suits['exo_outfit']['tier'],5)
        self.assertEqual(sum('nosorog' in k and t['tier']==6 for k,t in suits.items()),6)
        for k,t in suits.items():
            self.assertTrue(0<t['wear']<1 and 0<t['floor']<=1)
            for ba in t['zones'].values():
                for ap in (.05,.28,.5,.75,.99):
                    damaged,half,full=[self.model.armor(ap,ba,t['scale'],t['floor'],v) for v in (0,.5,1)]
                    self.assertTrue(0<full<=half<=damaged<=1,(k,ba,ap))

    def test_tracers_and_rounds(self):
        rounds=self.data['rounds']
        self.assertEqual((len(rounds),len(self.data['guns']),len(self.data['upgrades'])),(123,528,26))
        self.assertEqual(set(rounds),{s for ids in self.data['guns'].values() for s in ids})
        flags={k for k,r in rounds.items() if r['tracer']}
        self.assertEqual(flags,{'ammo_lz_'+key for key in b.build_ammo.TRACERS})
        self.assertEqual(len(flags),13)
        self.assertNotIn('ammo_lz_76254_hp',flags)
        self.assertNotEqual(rounds['ammo_lz_545_t']['role'],rounds['ammo_lz_545_bt']['role'])
        xml=ET.parse(b.CFG/'text/rus/st_lz_arsenal.xml')
        self.assertEqual(sum('[Т]' in elem.text for elem in xml.iter('text')),26)
        self.assertEqual((b.CFG/'mod_system_lz_arsenal.ltx').read_text('ascii').count('4to1_tracer = false'),123)
        for k,r in rounds.items():
            self.assertTrue(0<r['ap']<=1 and r['price']>0 and r['pellets']>=1,k)
        self.assertAlmostEqual(rounds['ammo_lz_g12_mag']['power'],99*1.65)
        self.assertAlmostEqual(rounds['ammo_lz_g12_ap']['power'],71*1.32)
        self.assertNotIn('ammo_gauss',rounds)
