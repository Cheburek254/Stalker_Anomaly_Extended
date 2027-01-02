import unittest
import os
import re
import sys
from pathlib import Path
import test_runtime
import test_surface35

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import story35
SC=ROOT/'mod/gamedata/scripts'

class Story(unittest.TestCase):
    def setUp(self):
        r=test_runtime.Runtime()
        r.setUp()
        self.run_lua=r.run_lua
        self.run_lua("""
        st=lz_story
        function first()
            for _,f in ipairs(hooks.actor_on_first_update)do
                if getfenv(f)==st then f() end
            end
        end
        function start_story()
            send("load_state",{})
            get_actor_true_community=function()return "stalker" end
            level.name=function()return "l01_escape" end
            first()
            assert(st.available())
        end
        """)
    def test_scenario_source(self):
        rows=story35.build()
        self.assertEqual(len(rows),40)
        self.assertEqual(sum(r['minutes'] for r in rows),3000)
        self.assertEqual(sum('a' in r for r in rows),6)
        self.assertEqual(story35.compile_rows(rows),(SC/'lz_episodes.script').read_bytes().replace(b'\\r\\n',b'\\n'))
        self.assertEqual(story35.guide(rows),(ROOT/'docs/return-address.md').read_text('utf8'))
        for i,r in enumerate(rows):
            if 'alt' in r:self.assertIn('a',rows[i-1])
            for key in ('text','goal','other','u','v'):
                import textwrap
                self.assertLessEqual(len(textwrap.wrap(r.get(key,''),63)),2 if key in ['u','v'] else 3)
    @unittest.skipUnless(os.getenv('LZ_GAME'),'needs task files')
    def test_native_quest_ids(self):
        task=Path(os.environ['LZ_GAME'])/'configs/misc/task'
        names=set()
        for k in ('ll','ms','oa'):
            names.update(re.findall(r'^\[(\w+)\]',(task/f'tm_lostzone_{k}.ltx').read_text('cp1251'),re.M))
        ids=set(re.findall(r'"(lttz_\w+)"',(SC/'lz_story.script').read_text('cp1251')))
        self.assertEqual(len([v for v in ids if v in names]),18)
        self.assertFalse({v for v in ids if not v.endswith('_done')}-names)
    def test_faction_and_natives(self):
        self.run_lua("""
        get_actor_true_community=function()return "dolg" end
        first();assert(not st.available())
        start_story()
        assert(not st.ticket().ok and not st.confirm({step=1,ok=true},0))
        st.native("lttz_ms_protect_brain_scorcher")
        local c=st.snapshot().counts
        assert(c["@legend"] and c["@defense"] and not c["@sin"])
        has_alife_info=function(k)return k=="operation_afterglow_complete" end
        st.ticket()
        assert(st.snapshot().counts["@glow"])
        """)
    def test_relay_and_radius(self):
        self.run_lua("""
        start_story()
        local d=86
        db.actor.position=function()return {distance_to=function()return d end} end
        SIMBOARD={smarts_by_names={esc_smart_terrain_4_9={position={}}}}
        assert(not st.listen())
        d=85;assert(st.listen() and not st.listen())
        local data={};send("save_state",data)
        send("load_state",data);assert(not st.listen() and st.snapshot().counts.tape==1)
        level.name=function()return "jupiter" end
        assert(not st.listen())
        """)
    def test_all_64_paths_with_reload_and_no_double_pay(self):
        self.run_lua("""
        local endings={}
        db.actor.iterate_ruck=function(a,fn)
            fn(a,{section=function()return "bandage" end})
            fn(a,{section=function()return "medkit" end})
        end
        for mask=0,63 do
            start_story()
            local vote=0
            local total=0
            local branch=mask
            for i,ep in ipairs(lz_episodes.episodes) do
                local q=st.ticket()
                assert(q.step==i)
                local alt=ep.alt and st.snapshot().choices[i-1]==2
                assert(q.goal==(alt and ep.other or ep.goal))
                local route=alt and ep.alt or ep.rule
                local path=route:match("^[^/]+")
                if mask%2==1 then path=route:match("[^/]+$") end
                for token in path:gmatch("%S+") do
                    local name,count=token:match("^([^:]+):?(%d*)$")
                    for n=1,tonumber(count) or 1 do st.note(name) end
                end
                q=st.ticket()
                assert(q.ok,i)
                if i%5==0 then
                    local d={};send("save_state",d);send("load_state",d)
                    assert(not st.confirm(q,0))
                    q=st.ticket()
                end
                local opt=0
                if ep.a then
                    opt=branch%2+1;branch=math.floor(branch/2)
                    assert(not st.confirm(q,0))
                    vote=vote+(opt==1 and 1 or -1)
                end
                assert(st.confirm(q,opt) and not st.confirm(q,opt))
                total=total+st.snapshot().ledger[i]
                assert(c.balance("RUB")==total and c.cash("RUB")==1000)
                if i==40 then assert(st.benefit()==opt+(vote<0 and 2 or 0)) end
            end
            assert(not st.ticket() and not st.listen())
            endings[st.benefit()]=true
            local d={};send("save_state",d);send("load_state",d)
            assert(st.benefit() and not st.ticket() and c.balance("RUB")==total)
            assert(lz_cashier.rate("esc_2_12_stalker_trader")==((st.benefit()%2==1) and 4 or 5))
        end
        for i=1,4 do assert(endings[i]) end
        """)
    def test_start_trade_and_bank_with_runtime_adapters(self):
        self.run_lua("""
        lz_shelter.hour=function()return 1 end
        lz_comms.status=function()return {bank=true,zone=true}end
        lz_comms.sync=lz_comms.status
        start_story()
        local choice=lz_family.offer("free")
        assert(choice and lz_family.confirm(choice))
        assert(st.confirm(st.ticket(),0))
        assert(not st.ticket().ok and c.balance("RUB")==450)
        assert(lz_family.record("job",2500))
        assert(c.settled(c.ticket(),0,{count=1,buy=false,label="bandage",npc=7},250,-250))
        assert(st.confirm(st.ticket(),0))
        assert(not st.ticket().ok)
        assert(lz_cashier.confirm(lz_cashier.offer("RUB",3,false)))
        assert(c.exchange(c.ticket(),0,"USD",1,-104))
        assert(st.confirm(st.ticket(),0))
        assert(c.balance("RUB")==2246 and c.balance("USD")==1)
        assert(st.snapshot().step==4 and not st.ticket().ok)
        """)
    def test_pda_archive_and_side_panels(self):
        r=test_surface35.LiveUI()
        r.setUp()
        r.lua("""
        local st=lz_story
        get_actor_true_community=function()return "stalker"end
        level.name=function()return "l01_escape" end
        for _,f in ipairs(hooks.actor_on_first_update)do if getfenv(f)==st then f()end end
        lz_comms.sync=function()return {zone=false,bank=false} end
        local w=window(UILZFinance)
        w:Refresh()
        assert(w.buttons[17].visible)
        w.actions[17]();assert(not w.buttons[10].visible)
        st.note("choice");w.actions[6]();w.actions[10]();w.actions[10]()
        assert(st.snapshot().step==2)
        w.actions[18]();assert(w.story.file==1)
        for i=1,12 do w.actions[10]() end
        assert(w.story.file==1)
        w.actions[9]();assert(w.story.file==12)
        w.actions[5]();assert(w.story.archive==1)
        w.actions[7]();w.actions[10]();assert(w.story.help==2)
        w.actions[8]();assert(w.story.tape==1)
        w.actions[1]();assert(not w.story and w.page==1)
        """)
    def test_npc_packs(self):
        self.run_lua("""
        getFS=function()return {exist=function()return true end}end
        local a
        local o={get_attachment=function()return a end,remove_attachment=function()a=nil end,
            get_bone_id=function()return 12 end,bone_name=function()return "bip01_spine1" end}
        function o:add_attachment(key,model)
            assert(not a)
            a={get_model=function()return model end,set_parent_bone=function(_,n)assert(n==12)end,
            set_type=function(_,n)assert(n==1)end,set_rotation=noop,set_scale=noop,set_position=noop}
            return a
        end
        for role,kind in pairs({courier="porter",guard="guard",medic="medbag"}) do
            local p={role=role}
            lz_population.dress(o,p,true)
            lz_population.dress(o,p,true)
            assert(a:get_model():find(kind))
        end
        lz_population.dress(o,{role="guard"},false);assert(not a)
        o.get_bone_id=function()return 65535 end
        lz_population.dress(o,{role="medic"},true);assert(not a)
        """)
