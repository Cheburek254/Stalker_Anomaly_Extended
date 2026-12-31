import os
from pathlib import Path
import re
import unittest
import test_runtime
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import people25


class People(unittest.TestCase):
    def setUp(self):
        fixture=test_runtime.Runtime()
        fixture.setUp()
        self.lua=fixture.run_lua
        self.lua("""
            api=lz_people; pop=lz_population; s=api.new()
            function create(id,side,group,key)
                return api.enroll(s,id,key or "unit"..id,"member"..id,side or "stalker",group or 1,6500,0)
            end
            p=create(1); q=create(2)
            function step(h,place,busy,open)
                local env={h=h,post=place,danger=0,busy=busy,open=open~=false,
                    markup=0,wage=function()return true end}
                api.shift(s,{p,q},env)
                return env.shop
            end
            hour=0
            lz_shelter.hour=function()return hour end
            function fire(name,...) for _,f in ipairs(hooks[name] or {}) do f(...) end end
        """)

    def test_identity_change_of_unit_and_recycled_id(self):
        self.lua("""
            p.cash=100;p.trust=42;p.bonds[q.uid]=23;q.bonds[p.uid]=9
            local moved=create(1,"freedom",77)
            assert(moved==p and moved.squad==77 and moved.side=="freedom" and moved.cash==100)
            local other=create(1,"stalker",1,"new")
            assert(other.uid~=p.uid and other.cash==0 and other.trust==0 and not q.bonds[p.uid])
            assert(s.retired==100 and not create(4,"zombied"))
        """)

    def test_single_payday_no_fictional_shifts(self):
        self.lua("""
            p.role="guard";q.role="courier"
            step(6,"a");local n=p.cash
            assert(n>0 and p.jobs==1 and p.action=="guard" and q.action=="guard")
            step(6,"b");step(11,"b");step(0,"b")
            assert(p.cash==n and p.jobs==1 and p.post=="a")
            step(12,nil);assert(p.jobs==1)
            step(18,"b");assert(p.action=="courier" and p.jobs==2)
            step(24,"b",true);assert(p.jobs==2 and p.action=="march")
            step(600,"c")
            assert(p.jobs<=3 and p.action~="courier")
            assert(p.cash==p.earned-p.paid-p.spent)
        """)

    def test_needs_rest_and_bonds(self):
        self.lua("""
            p.stock=0;p.food=22;p.water=31;q.kind=95;q.stock=2
            step(6,nil)
            assert(p.food>55 and p.bonds[q.uid]==9 and q.helped==1 and q.stock==1)
            p.stock=0;p.food=22;p.water=31;q.kind=0;q.stock=2
            step(12,nil)
            assert(p.action=="forage" and p.bonds[q.uid]==5)
            p.wound=70;p.energy=3
            step(18,nil)
            assert(p.action=="rest" and p.wound==52 and p.energy==76)
            p.cash=1000;p.wound=30;p.xp.aid=0;q.kind=90;q.xp.aid=500
            step(24,"a")
            assert(p.wound==0 and q.helped==2 and q.xp.aid>500 and p.bonds[q.uid]>=17)
            assert(q.log[2].kind=="help" and q.log[2].n>0)
            local before=p.energy
            api.casualty(s,2,1,true,27)
            assert(p.energy<before and p.trust==-35 and not p.bonds[q.uid] and not s.members[2])
            api.casualty(s,2,1,true,27);assert(p.trust==-35)
        """)

    def test_specialist_gear_stops_working_when_broken(self):
        self.lua("""
            p.role="courier";p.gear=3;p.stock=2;p.cash=10000
            assert(api.kit(p,"medic")==0 and api.kit(p,"courier")==3)
            step(6,"a");assert(p.stock==3)
            p.wear=34;assert(api.kit(p)==0)
            p.xp.repair=0;step(12,"a")
            assert(p.wear>=95 and api.kit(p)==3)
        """)

    def test_payroll_floor_and_daily_allocation(self):
        self.lua("""
            local d=lz_dispatch
            assert(not d.wage("stalker",-1,0) and not d.wage("stalker",100,1))
            assert(d.wage("stalker",1800,0) and not d.wage("stalker",1,0))
            local data={}
            d.save(data)
            local f=data.lz_dispatch.funds.stalker
            assert(f.cash==f.limit-1800)
            d.restore(data);assert(not d.wage("stalker",1,0))
            hour=24;assert(d.wage("stalker",250,24))
            d.save(data);f=data.lz_dispatch.funds.stalker;f.cash=f.reserve+32
            d.restore(data);assert(not d.wage("stalker",33,24) and d.wage("stalker",32,24))
            d.save(data);assert(data.lz_dispatch.funds.stalker.cash==f.reserve)
        """)

    def test_buyer_bankruptcy_stock_and_fallback(self):
        self.lua("""
            local m=api.market(s,"stalker",0,true)
            local n=m.till
            api.market(s,"stalker",22,true);assert(m.till==n)
            m.till=0;m.food=0
            api.market(s,"stalker",24,false)
            assert(m.till==0 and m.food==0)
            p.role="guard"
            local env={h=24,post="a",danger=0,open=false,markup=30,wage=function()return false end}
            api.shift(s,{p},env)
            assert(p.cash==0 and p.jobs==0 and p.missed==1)
            env.open=true;env.h=30
            api.shift(s,{p},env)
            assert(m.food>0 and p.action=="salvage" and p.cash>0)
            m.till=21500;api.market(s,"stalker",48,true);assert(m.till==21500)
        """)

    def test_upgrade_qualification_repair_and_withdrawals(self):
        self.lua("""
            p.role="guard";p.xp.combat=0;p.gear=1;p.cash=12000
            step(6,"a");assert(p.gear==1)
            p.xp.combat=144
            step(12,"a");assert(p.gear==2)
            p.xp.combat=600;p.wear=25
            step(18,"a");assert(p.wear>=90 and p.gear==2)
            p.cash=14000;p.energy=100
            step(24,"a");assert(p.gear==3 and p.upgrades==2)
            local n=p.cash
            assert(not api.withdraw(p,24,function()return false end) and p.cash==n)
            assert(api.withdraw(p,24,function(x)return x==800 end) and p.cash==n-800)
            assert(not api.withdraw(p,46,function()return true end) and p.cash==n-800)
        """)

    def native(self):
        self.lua("""
            ui_item={get_sec_name=tostring}
            local pos={distance_to=function()return distance end}
            function db.actor:id()return 0 end
            function db.actor:position()return pos end
            function db.actor:see()return visible end
            function npc:position()return pos end
            function npc:is_talking()return talking end
            function npc:best_enemy()return enemy end
            function npc:change_goodwill(n)score=score+n end
            function npc:object(k)return nil end
            function npc:item_in_slot()return nil end
            gun={hp=.5,section=function()return "wpn_ak74" end,
                condition=function(o)return o.hp end,set_condition=function(o,v)o.hp=v end}
            function npc:best_weapon()return gun end
            score,visible,story=0,true,false
            level.present=function()return true end
            function get_object_story_id(id)return story and id==7 or false end
            se={id=7,section_name=function()return "sim_default_stalker_0" end,
                profile_name=function()return "novice" end,character_name=function()return "Test" end,
                rank=function()return 4000 end,alive=function()return true end}
            squad={id=22,common=true,player_id="stalker",current_target_id=44,position=pos,current_action=1,
                section_name=function()return "stalker_sim_squad_novice" end}
            function squad:squad_members()
                local done=false
                return function()
                    if not done then done=true;return {id=7,object=se} end
                end
            end
            function alife_object(n)if n==22 then return squad elseif n==7 then return se end end
            SIMBOARD={smarts={[44]={smrt={name=function()return "camp" end,position=pos}}}}
            function visit() fire("squad_on_update",squad) end
            function dump() local d={}; fire("save_state",d);return d end
            function field() return pop.contacts()[1] end
        """)

    def test_eligibility_before_entire_squad_and_per_member(self):
        self.native()
        self.lua("""
            function IsWarfare()return true end
            visit();assert(not dump().lz_people)
            IsWarfare=nil
            axr_companions={companion_squads={[22]=true}}
            visit();assert(not dump().lz_people)
            axr_companions=nil
            story=true;visit();assert(not field())
            story=false;hour=1;visit();assert(field().id==7)
            distance=26;assert(not field());distance=4
            visible=false;assert(not field());visible=true
            function npc:relation()return game_object.enemy end
            assert(not field())
        """)

    def test_gift_confirmation_and_pda(self):
        self.native()
        self.lua("""
            visit()
            local p=field();p.food=22;p.stock=0
            p.trust=20;assert(pop.bargain(npc,0)==4)
            p.trust=50;assert(pop.bargain(npc,15)==20 and pop.bargain(npc,0)==8)
            p.trust=0;assert(pop.bargain(npc,0)==0)
            local w={contacts={index=1},lines={}}
            function w:Refresh(msg)
                lz_contacts_pda.draw(self,function(w,n,v)w.lines[n]=v end,noop,msg)
            end
            w:Refresh()
            local a=lz_contacts_pda.action
            a(w,4);assert(w.contacts.history and w.lines[9]);a(w,4)
            a(w,6);assert(w.contacts.pending);a(w,14);assert(db.actor:money()==1000)
            local ticket=pop.offer(p)
            distance=5;assert(not pop.help(ticket));distance=4
            local save=dump();fire("load_state",save)
            assert(not pop.help(ticket));p=field()
            ticket=pop.offer(p);db.actor.cash=20
            assert(not pop.help(ticket))
            db.actor.cash=1000;assert(pop.help(ticket) and not pop.help(ticket))
            assert(p.food==84 and db.actor.cash==650 and p.trust==10 and score==10)
            pop.traded(npc,500);pop.traded(npc,1000);assert(score==12)
            fire("npc_on_hit_callback",npc,.2,nil,db.actor)
            assert(p.wound==30 and p.trust==-10)
            assert(save.lz_people.members[7].trust==0)
        """)

    def test_real_wallet_equipment_once_and_death(self):
        self.native()
        self.lua("""
            fails=true;created=0
            function alife_create(sec,o,inside)
                assert(o==npc and sec=="bandage" and inside)
                if fails then return end
                created=created+1
                return {}
            end
            visit()
            local p=field()
            p.cash,p.earned=9500,9500
            hour=24;visit()
            assert(p.paid==800 and npc.cash==1300 and created==0)
            assert(gun.hp>.61 and gun.hp<.63 and p.gun_pct==62)
            local before=p.cash
            visit();assert(p.cash==before)
            local d=dump();fire("load_state",d);visit();p=field()
            assert(p.cash==before and npc.cash==1300)
            fails=false;hour=48;visit();assert(created==1)
            hour=72;visit();assert(created==1)
            fire("squad_on_npc_death",squad,se,nil)
            assert(not field() and not dump().lz_people.members[7])
            fire("server_entity_on_unregister",se,"se_stalker")
        """)

    @unittest.skipUnless(os.getenv('LZ_GAME'),'needs game configs')
    def test_all_twelve_factions_have_ordinary_squads(self):
        factions=set()
        for path in (Path(os.environ['LZ_GAME'])/'configs/misc').rglob('*squad*.ltx'):
            for entry in re.split(r'(?m)^\[',path.read_text("cp1251",errors="replace")):
                if not re.match(r'\w+_sim_squad_(novice|advanced|veteran)\]',entry):continue
                if re.search(r'(?m)^common\s*=\s*true',entry):
                    factions.add(re.search(r'(?m)^faction\s*=\s*(\w+)',entry)[1])
        self.assertFalse(set(people25.SIDES)-factions)

    def test_42d_replay(self):
        run=people25.engine()
        for side in people25.SIDES:
            a,n=run(side,153,'normal',True)
            b,m=run(side,153,'normal',True)
            self.assertEqual(n,m)
            for i in range(1,9):
                self.assertEqual(a[i].cash,b[i].cash)
                self.assertEqual(len(a[i].days),42)
                self.assertGreater(a[i].earned,0)
                self.assertEqual(a[i].earned,a[i].cash+a[i].paid+a[i].spent)
