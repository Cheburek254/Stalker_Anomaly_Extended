from pathlib import Path
import csv
import os
import re
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import scenarios, clothes, payload
from economy import ROOT,parse

GAME=os.getenv('LZ_GAME')
CFG=ROOT/'mod/gamedata/configs'


class Homes(unittest.TestCase):
    def setUp(self):
        self.vm=scenarios.engine('lz_home','lz_shelter','lz_home_pda','lz_bench','lz_enterprise')
        self.lua=self.vm.execute
        self.lua("""
            function noop() end
            GetARGB=noop
            function pt(x,y,z)
                return {x=x,y=y,z=z,distance_to=function(p,q)
                    return math.sqrt((p.x-q.x)^2+(p.y-q.y)^2+(p.z-q.z)^2)
                end}
            end
            function vector()return {set=function(_,x,y,z)return pt(x,y,z) end}end
            function obj(n,k,pos)
                local t={id=function()return n end,section=function()return k end,
                    name=function()return k..n end,position=function()return pos end,alive=function()return true end}
                t.items={}
                function t:iterate_inventory_box(f)for _,v in ipairs(self.items)do f(self,v) end end
                function t:weight()return .5 end
                objects[n]=t
                return t
            end
            objects={}
            h=lz_home; l=lz_shelter
            hooks={}
            function RegisterScriptCallback(k,f)hooks[k]=f end
            h.on_game_start()
            l.on_game_start()
            h.load_state({})
            level={present=function()return true end,name=function()return map end,
                object_by_id=function(id)return objects[id] end,
                iterate_nearest=function(p,d,fn)for _,o in ipairs(visitors or {})do if fn(o)then break end end end,
                get_start_time=function()return 0 end}
            alife_object=level.object_by_id
            function IsMonster(o)return o.enemy end
            function IsStalker(o)return false end
            function IsAmmo(o)return o:section()=='ammo' end
            function get_object_story_id(id)return story end
            clock=30
            game={translate_string=tostring,get_game_time=function()return {diffSec=function()return clock*3600 end}end}
            function time_global()return 100 end
            actor_menu={set_msg=function(_,s)message=s end}
            ui_events={WINDOW_KEY_RELEASED=2}
            DIK_keys={DIK_HOME=1,DIK_J=2,DIK_END=3}
            ui_inventory={UIInventory={OnKeyboard=noop,UpdateInventories=noop}}
            function GetEvent(k)return k=='other' and 55 or false end
            surge_manager={};psi_storm_manager={};ui_sleep_dialog={}
            hooks.actor_on_first_update()
            st={player_created_stashes={}}
            alife_storage_manager={get_state=function()return st end}
            SIMBOARD={smarts_by_names={}}
            local a=obj(0,'actor')
            db={actor=a}
            function a:position()return p end
            cash=999999
            function a:money()return cash end
            function a:give_money(n)cash=cash+n end
            function site(i)
                map=h.sites[i].map
                local x=i*20
                p=pt(x,3,2)
                smart={position=pt(x,3,0)}
                SIMBOARD.smarts_by_names[h.sites[i].id]=smart
                box=obj(i,'inv_backpack',pt(x+1,3,2))
                st.player_created_stashes[i]='itm_backpack'
                return box
            end
            function prepare(i)
                site(i)
                assert(h.start(i,28))
                assert(h.mark(i,map,pt(i*20-2,3,0),smart,true))
                assert(h.mark(i,map,pt(i*20+2,3,5),smart,false))
                assert(l.bind(box))
                assert(l.inspect(i))
                clock=clock+6
                assert(l.inspect(i))
            end
            function own(i)
                prepare(i)
                assert(l.purchase(i,'repair',h.sites[i].price))
                assert(lz_bench.at_base())
            end
        """)

    def test_six_isolated_rooms_save_reload(self):
        self.lua("""
            assert(not h.start(3,27))
            for i,s in ipairs(h.sites) do
                assert(lz_enterprise.protected(s.id))
                own(i)
                local a=obj(500+i,'ammo')
                function a:ammo_get_count()return i end
                box.items={a,a,obj(400+i,'food')}
                assert(l.scan(i) and h.get(i).report.total==2)
            end
            local d={}
            hooks.save_state(d)
            h.get(2).report.rows.ammo.ammo=99
            hooks.load_state(d)
            for i,s in ipairs(h.sites) do
                assert(h.get(i).report.rows.ammo.ammo==i)
                assert(h.get(i).report.mass==1 and h.get(i).box.id==i)
                assert(h.inside(s.map,pt(i*20,3,2))==i)
                assert(not h.inside(s.map,pt(i*20,6,2)))
                assert(not h.inside('other',pt(i*20,3,2)))
                assert(not h.inside(s.map,pt(i*20+2.01,3,2)))
            end
            hooks.load_state({})
            assert(not h.get(1))
        """)

    def test_engine_vectors_and_damaged_report(self):
        self.lua("""
            local function vec(x,y,z)
                local v=newproxy(true)
                getmetatable(v).__index=pt(x,y,z)
                return v
            end
            site(1)
            assert(h.start(1,1))
            assert(h.mark(1,map,vec(18,3,0),smart,true))
            assert(h.mark(1,map,vec(22,3,5),smart,false))
            assert(l.bind(box))
            assert(l.inspect(1))
            clock=clock+6
            assert(l.inspect(1) and l.purchase(1,'repair',6500))
            local d={}
            hooks.save_state(d)
            d.lz_homes.entries[h.sites[1].id].report.rows.food={count='bad'}
            hooks.load_state(d)
            assert(h.here()==1 and not h.get(1).report)
            assert(l.scan(1) and h.get(1).report.total==0)
        """)

    def test_invalid_claims(self):
        self.lua("""
            site(1)
            assert(h.start(1,1))
            assert(not h.mark(1,'other',p,smart,true))
            assert(not h.mark(1,map,pt(90,3,0),smart,true))
            assert(l.mark(1,true))
            for _,b in ipairs({pt(29,3,11),pt(21,3,6),pt(24,5,7),pt(40,3,6)})do
                assert(not h.mark(1,map,b,smart,false))
            end
            assert(h.mark(1,map,pt(24,3,7),smart,false))
            st.player_created_stashes[1]=nil
            assert(not l.bind(box))
            st.player_created_stashes[1]='pack'
            assert(not h.attach(1,map,p,1,'inv_backpack','fake',pt(20,3,1)))
            assert(not h.attach(1,map,p,1,'inventory_box','fake',p))
            assert(l.bind(box))
            assert(not h.here())
            assert(not h.matches(1,obj(1,'inv_backpack',pt(25,3,2))))
            assert(not h.bounds({},{}))
        """)

    def test_hunt_and_alternate_route(self):
        self.lua("""
            site(1)
            assert(h.start(1,0))
            assert(not h.kill(1,map,p,smart,22,'dog_normal'))
            assert(not h.kill(1,map,p,smart,22,'tushkano_fake'))
            assert(not h.kill(1,map,pt(125,3,2),smart,22,'tushkano_normal'))
            local a=obj(88,'tushkano_normal',p)
            hooks.monster_on_death_callback(a,nil)
            hooks.monster_on_death_callback(a,box)
            assert(h.get(1).hits==0)
            hooks.monster_on_death_callback(a,db.actor)
            hooks.monster_on_death_callback(a,db.actor)
            assert(h.get(1).hits==1)
            assert(h.kill(1,map,p,smart,22,'tushkano_normal') and h.surveyed(1,0))
            prepare(2)
            assert(h.surveyed(2,clock))
            assert(not h.inspect(2,map,p,clock,true))
            assert(h.inspect(2,map,p,clock,false))
            assert(h.inspect(2,map,p,clock+5.99,false) and not h.surveyed(2,clock+5.99))
            assert(not h.surveyed(2,clock+6))
            assert(h.inspect(2,map,p,clock+6,false) and h.surveyed(2,clock+6))
        """)

    def test_cash_and_stale_confirmations(self):
        self.lua("""
            prepare(1)
            cash=6499
            assert(not l.purchase(1,'repair',6500) and cash==6499)
            cash=25000
            assert(not l.purchase(1,'repair',1))
            local credit=db.actor.give_money
            db.actor.give_money=function()end
            assert(not l.purchase(1,'repair',6500) and cash==25000)
            db.actor.give_money=credit
            p.x=p.x+5
            assert(not l.purchase(1,'repair',6500))
            p.x=p.x-5
            assert(l.purchase(1,'repair',6500) and cash==18500)
            assert(not l.purchase(1,'repair',6500))
            assert(l.purchase(1,'bed',3500) and not l.purchase(1,'bed',3500))
            assert(l.purchase(1,'rack',5500) and cash==9500)
            assert(not l.purchase(1,'rack',5500))
            assert(not l.mark(1,true))
        """)

    def test_safety_and_neighbours(self):
        self.lua("""
            own(1)
            local function hit(ok)
                local flags={ret_value=true}
                local ev={power=1,draftsman=db.actor}
                hooks.actor_on_before_hit(ev,1,flags)
                assert(flags.ret_value==ok and ev.power==(ok and 1 or 0))
                flags.ret_value=true
                hooks.monster_on_before_hit(box,ev,1,flags)
                assert(flags.ret_value==ok)
                flags.ret_value=true
                hooks.actor_on_weapon_before_fire(flags)
                assert(flags.ret_value==ok)
                for _,mod in ipairs({surge_manager,psi_storm_manager,ui_sleep_dialog}) do
                    assert(mod.GetEvent("current_safe_cover")==not ok and mod.GetEvent('other')==55)
                end
            end
            hit(false)
            p.x=p.x+3;hit(true);p.x=p.x-3
            local monster=obj(51,'dog_normal',p)
            function monster:level_vertex_id()return 55 end
            function monster:accessible(v)return v==6 end
            function monster:set_npc_position(v) moved=v end
            function level.vertex_in_direction()return 6 end
            function level.vertex_position()return pt(29,3,3) end
            story='quest';assert(not l.evict(monster) and not moved)
            story=nil;assert(l.evict(monster) and moved.x==29)
            map='other';assert(not l.evict(monster))
        """)

    def test_ownership_loss_and_empty_box(self):
        self.lua("""
            own(1)
            local event={stash_id=1,cancel=false}
            hooks.actor_on_stash_remove(event)
            assert(event.cancel and h.get(1).report.total==0)
            local other=obj(22,'inv_backpack',p)
            st.player_created_stashes[22]='pack'
            assert(not l.bind(other))
            objects[1]=nil
            assert(l.bind(other) and h.get(1).box.id==22)
            local e={stash_id=1,cancel=false}
            hooks.actor_on_stash_remove(e)
            assert(not e.cancel)
            map='other'
            assert(not l.scan(1) and not l.box(1))
        """)

    def test_rack_preserves_pinned_and_quest_items(self):
        self.lua("""
            own(1)
            local ui=setmetatable({mode='loot',holding_ctrl=true,GetPartner=function()return box end,
               CC={actor_bag={GetCell_ID=function()return true end}}},{__index=ui_inventory.UIInventory})
            local g={ids={},pos={}}
            local moved={}
            for id=10,14 do
                local o=obj(id,'thing'..id)
                table.insert(g.ids,id)
                g.pos[id]={sec=o:section(),pin=id==11,z=id==12 and 'pockets' or 'pack'}
            end
            function SYS_GetParam(_,k,f)return k=='thing13' end
            lz_ruck={current=function()return g end}
            function ui:Cond_Move(o)return o:id()~=14 end
            function ui:Action_Move(o,k)assert(k=="actor_bag");table.insert(moved,o:id()) end
            ui:OnKeyboard(2,2)
            assert(#moved==0)
            assert(l.purchase(1,'rack',5500))
            ui:OnKeyboard(2,2)
            assert(#moved==1 and moved[1]==10)
        """)

    def test_room_shortcuts_revalidate_after_inventory_closes(self):
        self.lua("""
            own(1)
            local ui=setmetatable({mode='inventory',holding_ctrl=true,Close=noop},
                {__index=ui_inventory.UIInventory})
            local pending,opened,slept
            function CreateTimeEvent(_,k,delay,run)
                assert(k=='lz_room_use' and delay>=.2)
                pending=run
            end
            ui_inventory.start=function(mode,o)assert(mode=='loot');opened=o end
            ui_sleep_dialog.sleep=function()slept=true end
            ui:OnKeyboard(DIK_keys.DIK_END,2)
            assert(not pending and message=='st_lz_home_bed_tip')
            assert(l.purchase(1,'bed',3500))
            for _,key in ipairs({DIK_keys.DIK_HOME,DIK_keys.DIK_END}) do
                ui:OnKeyboard(key,2)
                p.x=24
                assert(pending() and not opened and not slept)
                p.x=20
            end
            ui:OnKeyboard(DIK_keys.DIK_HOME,2)
            assert(pending() and opened==box and not slept)
            ui:OnKeyboard(DIK_keys.DIK_END,2)
            assert(pending() and slept)
        """)

    def test_pda_requires_confirmation(self):
        self.lua("""
            local w=setmetatable({index=1,page=1,rows={},buttons={}},{__index=UILZHome})
            for i=1,15 do
                w.rows[i]={SetTextColor=noop,SetText=noop}
                w.buttons[i]={Show=noop,TextControl=function()return {SetText=noop} end}
            end
            prepare(1)
            local before=cash
            w:Action(9)
            assert(w.pending and cash==before)
            w:Action(14)
            assert(not w.pending and cash==before)
            w:Action(9)
            local enemy=obj(66,'dog',p)
            enemy.enemy=true
            visitors={enemy}
            w:Action(15)
            assert(not h.get(1).owned and cash==before)
            visitors={}
            l.inspect(1);clock=clock+6;l.inspect(1)
            w:Action(9);w:Action(15)
            assert(h.get(1).owned and cash==before-6500)
            w:Action(15)
            assert(cash==before-6500)
        """)

    @unittest.skipUnless(GAME,"needs extracted Anomaly")
    def test_real_locations_and_labels(self):
        cfg=Path(GAME)/'configs'
        levels=(cfg/'game_levels.ltx').read_text('cp1251')
        labels={e.attrib['id'] for e in ET.parse(CFG/'text/rus/st_lz_home.xml').iter('string')}
        self.assertIn(CFG/'text/rus/st_lz_home.xml',payload.files())
        for i,s in self.vm.globals().h.sites.items():
            self.assertIn(s.map,levels)
            path=list((cfg/'scripts').glob('*/smart/'+s.id+'.ltx'))
            self.assertEqual(len(path),1,s.id)
            self.assertIn('smart_terrain',parse(path[0]))
            for k in ('title','job','hunt','repair'):
                self.assertIn('st_lz_home_'+k+str(i),labels)
        for k in ('lz_home','lz_home_pda','lz_shelter'):
            text=(scenarios.SCRIPTS/(k+'.script')).read_text('ascii')
            self.assertNotIn('alife_create(',text)
            self.assertNotIn('alife_release(',text)

    def test_unique_supply_profiles(self):
        self.assertEqual(len(clothes.ALL),39)
        self.assertEqual(len(clothes.SOURCE),27)
        files=list((CFG/'items/trade').glob('mod_trade_*_lz_arsenal.ltx'))
        with (ROOT/'data/traders.csv').open(encoding='utf-8-sig') as f:
            traders=list(csv.DictReader(f,delimiter=';'))
        for shop,items in clothes.SPECIAL.items():
            self.assertEqual(len(items),3)
            sellers=[row for row in traders if row['profile']=='trade_'+shop]
            self.assertEqual(len(sellers),2 if shop=='freedom' else 1)
            for key,slot,name,price,mass,carry,pocket,rank in items:
                found=[]
                for path in files:
                    for part in path.read_text('ascii').split('!['):
                        if part.startswith('supplies_') and 'lz_cloth_'+key+' = ' in part:
                            found.append((path.name,part.split(']')[0]))
                self.assertEqual(found,[(f'mod_trade_{shop}_lz_arsenal.ltx',
                    'supplies_generic' if shop=='stalker_butcher' else 'supplies_'+str(rank))])
                self.assertGreater(price,0)
                self.assertTrue(all(int(n)<=lim for n,lim in zip(pocket.split('x'),(2,2) if slot=='upper' else (3,1))))
