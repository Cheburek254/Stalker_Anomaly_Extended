from pathlib import Path
import tempfile
import sys
import unittest
from lupa.luajit21 import LuaRuntime

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import analyze35 as analyzer
import diagnostics35 as diag


class Observer(unittest.TestCase):
    def setUp(self):
        self.vm=vm=LuaRuntime(encoding='cp1251')
        vm.execute((ROOT/'tools/sandbox35.lua').read_bytes())
        vm.execute("""
        lines={}; now=100; DIK_keys={DIK_F10=68}
        function time_global()return now end
        function printf(s)table.insert(lines,s)end
        function device()return {is_paused=function()return false end}end
        lz_shelter={hour=function()return 1.5 end}
        lz_cashier={confirm=function(q)return nil,42,nil,q.op end}
        lz_population={help=function()error("game error")end}
        lz_base={confirm=function()return false,"changed" end}
        """)
        g=vm.globals()
        g.load_module('lz_core',(ROOT/'mod/gamedata/scripts/lz_core.script').read_bytes())
        g.load_module(diag.SRC.stem,diag.SRC.read_bytes())
        vm.execute("""
        lz_core.on_game_start()
        zzz_lz_diagnostics.on_game_start()
        zzz_lz_diagnostics.on_game_start()
        send("load_state",{})
        send("actor_on_first_update")
        """)
    def log(self):
        return self.vm.eval('table.concat(lines,"|")')
    def test_return_and_error_transparency(self):
        self.vm.execute("""
        local function check(...)
            assert(select('#',...)==4)
            local a,b,c,d=...
            assert(a==nil and b==42 and c==nil and d=="pay")
        end
        check(lz_cashier.confirm({op="pay"}))
        local ok,err=pcall(lz_population.help)
        assert(not ok and err:find("game error"))
        local ok,why=lz_base.confirm()
        assert(ok==false and why=="changed")
        printf=function()error("observer failure")end
        check(lz_cashier.confirm({op="pay"}))
        """)
        self.assertIn('result=deny',self.log())
        self.assertEqual(self.log().count('event=boot'),1)
    def test_rate_limit_and_marker(self):
        self.vm.execute("""
        send("on_key_press",12)
        for i=1,10000 do send("actor_on_weapon_fired"); send("actor_on_update") end
        for i=1,150 do send("actor_on_item_take",{section=function()return "bandage" end}) end
        now=17100;send("actor_on_update");send("on_key_press",68)
        """)
        data=self.log()
        self.assertIn('shots=10000',data)
        self.assertIn('item_take=150',data)
        self.assertEqual(data.count('event=mark'),1)
        self.assertEqual(data.count('event=item_take'),12)
        self.assertEqual(data.count('event=state'),3)
        self.assertNotIn('observer_error',data)
    def test_save_reload_and_receipts(self):
        self.vm.execute("""
        local function sale()
            assert(lz_core.settled(lz_core.ticket(),1,{npc=1,buy=false,count=1,label="test"},50,-50))
        end
        local d={};send("save_state",d)
        for k in pairs(d) do assert(k=="living_zone") end
        sale(); now=700; send("actor_on_update")
        send("load_state",d);send("actor_on_first_update")
        sale();send("save_state",{})
        assert(d.living_zone.next_id==1)
        """)
        self.assertEqual(self.log().count('event=receipt'),2)
        self.assertNotIn('event=rollback',self.log())
        self.assertNotIn('observer_error',self.log())
    def test_delay_and_recovery(self):
        self.vm.execute("""
        now=5200;send("actor_on_update");now=5601;send("actor_on_update")
        now=6100;send("actor_on_update")
        send("actor_on_item_use",{})
        send("actor_on_item_use",{})
        send("actor_on_item_use",{section=function()return "bread" end})
        """)
        self.assertEqual(self.log().count('event=delay'),1)
        self.assertEqual(self.log().count('observer_error'),1)
        self.assertIn('section=bread',self.log())


class Reader(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.log=self.root/'xray_test.log'
    def run_events(self,*events,tail='[xrLogger] InternalCloseLog',encoding='utf8'):
        turn=0
        lines=['[Living Zone] 0.35.9 core ready']
        for n,event in enumerate(('boot build=0.35.9','ready')+events,1):
            if event=='load':
                turn+=1
            lines.append(f'[LZTEST] v=1 seq={n} load={turn} ms=1 map=bar event={event}')
        self.log.write_bytes(('\n'.join(lines)+'\n'+tail).encode(encoding))
        return analyzer.render([self.log],self.root)[0]
    def test_normal_rollback_and_counters(self):
        r=self.run_events('receipt id=8','load','receipt id=8','counts shots=22','counts shots=44')
        self.assertEqual(r['types'],{})
        self.assertEqual(r['counts']['sum.shots'],66)
    def test_double_debit_negative_and_context(self):
        r=self.run_events('receipt id=2','receipt id=2','state bank_USD=-1 cash_RUB=nan','mark id=7',
                          'begin call=14 op=family.confirm',tail='FATAL ERROR\nошибка <script>\n'+r'D:\Users\PrivateUser\secret',encoding='cp1251')
        self.assertEqual(r['totals']['P1'],4)
        self.assertEqual(r['totals']['P0'],1)
        self.assertEqual(r['totals']['Метка'],1)
        self.assertIn('family.confirm',next(f for f in r['findings'] if f['rank']=='P0')['context'][-1])
        page=(self.root/'analysis35.html').read_text('utf8')
        self.assertIn('ошибка &lt;script&gt;',page)
        self.assertNotIn('PrivateUser',page)
    def test_story_boundaries(self):
        r=self.run_events('state chapter=5','state chapter=3','state chapter=41','load','state chapter=1','state chapter=41 ending=3')
        self.assertEqual(r['types']['Откат или неверный номер главы'],1)
        self.assertEqual(r['types']['Нет эпилога после финала'],1)
    def test_warning_signals(self):
        r=self.run_events(*(['begin call=1 op=test','end call=1 op=test result=deny reason=funds']*3),
                          'delay dt=500','observer_error at=ledger',tail='[Living Zone] receipt skipped: nil')
        self.assertEqual(r['totals']['P1'],2)
        self.assertIn('Повторные отказы',r['types'])
    def test_legacy_and_sequence(self):
        self.log.write_text('[Living Zone] 0.7 core ready\n[LZTEST] v=1 seq=7 load=1 event=load\n[LZTEST] v=1 seq=9 load=1 event=ready\n[LZTEST] bad')
        r=analyzer.analyze(self.log)
        self.assertEqual(r['totals']['Версия'],2)
        self.assertEqual(r['totals']['P2'],2)
    def test_mo2_scope(self):
        root=self.root
        (root/'portable.txt').touch()
        profile=root/'profiles/Living Zone/modlist.txt'
        profile.parent.mkdir(parents=True)
        profile.write_bytes(b'# Test\r\n+Living Zone\r\n-Extra\r\n')
        core=root/'mods/Living Zone/gamedata/scripts/lz_core.script'
        core.parent.mkdir(parents=True)
        core.write_bytes(b'[Living Zone] 0.35.9 core ready')
        from unittest.mock import patch
        with patch.object(diag,'OUT',root):
            for _ in range(2):
                diag.deploy(root,diag.content(diag.SRC))
            self.assertEqual(profile.read_bytes(),b'# Test\r\n+Living Zone Diagnostics\r\n+Living Zone\r\n-Extra\r\n')
            (root/'mods'/diag.NAME/'extra.txt').touch()
            with self.assertRaises(ValueError):
                diag.deploy(root,diag.content(diag.SRC))
