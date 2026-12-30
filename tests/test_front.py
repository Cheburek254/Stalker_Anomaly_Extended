import os
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import campaign as sim
from economy import ROOT,parse,lookup


class Front(unittest.TestCase):
    def setUp(self):
        self.vm=sim.engine()
        self.lua=self.vm.execute
        for name in ('lz_patrol','lz_dispatch','lz_jobs_pda','lz_modules_pda','lz_base','lz_base_pda','lz_home_pda'):
            self.lua("""return function(name,s)
                local env=setmetatable({},{__index=_G})
                _G[name]=env
                setfenv(assert(loadstring(s,name)),env)()
            end""")(name,(ROOT/f'mod/gamedata/scripts/{name}.script').read_bytes())
        self.lua("""
            function noop()end
            hooks={}
            function RegisterScriptCallback(k,f)hooks[k]=f end
            r=lz_roads; f=lz_factions; d=lz_depot
            m=lz_supply.new(0)
            s=f.new(m)
            gate="mar_smart_terrain_8_8"
            alt="mar_smart_terrain_10_10"
            for _,side in ipairs({"csky","renegade","stalker","bandit","dolg"}) do
                f.add_team(s,side,"hq_"..side,50000)
            end
            f.hostile(s,"csky","renegade",true)
            f.hostile(s,"bandit","dolg",true)
            for _,k in ipairs({gate,alt}) do
                assert(f.add_post(s,k,"perimeter","csky",0,10,{csky=true,renegade=true}))
            end
            r.enable(s)
            local p={target=10,base=500,ask=1,bid=.2}
            for _,id in ipairs({"a","b"}) do
                lz_supply.add_shop(m,id,"area",10000)
                lz_supply.add_item(m,id,"ammo",p,id=="a" and 30 or 3)
            end
            link=r.connect(s,"csky","a","b","ammo",gate,alt)
            function jump(h)s.hour=h;m.hour=h end
        """)

    def test_return_and_bypass_conserve_cargo_and_invoice(self):
        self.lua("""
            local a,b=m.shops.a,m.shops.b
            r.transit(s)
            local id=link.ship
            assert(id and a.goods.ammo.stock==23 and b.goods.ammo.incoming==7)
            local ask,bid=lz_supply.prices(m,"b","ammo")
            local old=lz_supply.quote(m,"b","ammo","buy")
            r.battle(s,gate)
            jump(6);r.transit(s)
            assert(m.routes[id].status=="delayed")
            local high,other=lz_supply.prices(m,"b","ammo")
            assert(high>ask and bid==other and not lz_supply.trade(m,old,5000,0))
            jump(18);r.battle(s,gate);r.battle(s,alt)
            jump(30);r.transit(s)
            assert(m.routes[id].status=="return" and not link.ship)
            assert(a.goods.ammo.stock==30 and b.goods.ammo.incoming==0)
            assert(a.cash==10000 and b.cash==10000 and not lz_supply.route(m,id,"arrive"))
            jump(36);r.battle(s,gate);r.transit(s)
            assert(link.via==alt and link.eta==48)
            jump(48);r.transit(s)
            assert(b.goods.ammo.stock==10 and a.cash+b.cash==20000 and s.roads.arrivals==7)
        """)

    def test_patrol_rotation_handoff_and_peace(self):
        self.lua("""
            for _,side in ipairs({"bandit","dolg"}) do
                f.add_squad(s,side,side,side=="dolg" and 9 or 4)
                s.squads[side].fed=true
                assert(r.enroll(s,side,3))
                assert(not r.enroll(s,side,3) and not r.enroll(s,side,1))
            end
            local q=s.squads.dolg
            lz_world.handoff(q,true)
            r.patrol(s)
            assert(q.wallet==0 and not q.waypoint and s.roads.fights==0)
            lz_world.handoff(q,false)
            s.squads.bandit.patrol.index=1
            r.patrol(s)
            assert(s.roads.fights==1 and s.squads.bandit.wounds==1 and q.patrolling)
            assert(q.wallet==s.teams.dolg.sortie)
            local prev=q.waypoint
            r.patrol(s)
            assert(q.waypoint~=prev)
            q.fatigue=6
            r.patrol(s)
            assert(not q.patrolling and q.action=="return")
            assert(f.broker(s,"dolg","bandit","truce",48))
            for _,v in pairs(s.squads)do v.wounds=0;v.fatigue=0;v.action="idle";v.patrol.index=1 end
            r.patrol(s)
            assert(s.roads.fights==1)
        """)

    def test_native_target_selection_and_price_expiry(self):
        self.lua("""
            now=0
            lz_shelter={hour=function()return now end}
            relation_registry={community_relation=function()return -1000 end}
            local pos={distance_to=function()return 5 end}
            function point(id,name)return {id=id,name=function()return name end,position=pos,
                evaluate_prior=function()return 1 end,target_precondition=function()return true end} end
            local one,two=point(10,gate),point(11,alt)
            SIMBOARD={smarts={[10]={smrt=one}},smarts_by_names={[alt]=two},get_squad_target=function()return "native" end}
            simulation_objects={available_by_id={[11]=true}}
            function get_object_story_id()return story end
            local q={id=3,common=true,current_target_id=10,current_action=1,player_id="csky",position=pos,
                section_name=function()return "csky_sim_squad_novice" end}
            local p=lz_patrol
            p.on_game_start()
            hooks.actor_on_first_update()
            hooks.actor_on_first_update()
            assert(SIMBOARD:get_squad_target(q)==two)
            IsWarfare=function()return true end
            assert(SIMBOARD:get_squad_target(q)=="native")
            IsWarfare=nil
            for _,k in ipairs({"online","action_condlist","disabled","rush","random_targets"})do
                q[k]=true;assert(SIMBOARD:get_squad_target(q)=="native");q[k]=nil
            end
            story="quest";assert(SIMBOARD:get_squad_target(q)=="native");story=nil
            axr_companions={companion_squads={[3]=true}}
            assert(SIMBOARD:get_squad_target(q)=="native");axr_companions=nil
            q.player_id="renegade"
            local function price()return p.factor("k00_marsh","ammo_9x18_fmj") end
            q.current_action=0
            hooks.squad_on_update(q);now=2;hooks.squad_on_update(q)
            assert(price()==1)
            q.current_action=1
            hooks.squad_on_update(q);now=3;hooks.squad_on_update(q)
            assert(price()==1.3 and p.factor("k00_marsh","wpn_ak74")==1)
            local data={}
            hooks.save_state(data);hooks.load_state({})
            assert(price()==1)
            hooks.load_state(data)
            assert(p.report(gate).owner=="renegade")
            assert(price()==1.3);now=7;assert(price()==1)
            hooks.squad_on_npc_death(q,{id=4,position=pos},{id=5})
            assert(price()==1.12)
            now=25;assert(price()==1)
            assert(not p.report(gate).owner and p.report(gate).hot==0)
        """)

    def test_pda_roads_can_be_viewed_before_claiming_a_home(self):
        self.lua("""
            GetARGB=noop
            lz_shelter={tr=tostring,hour=function()return 5 end,smart=noop}
            function lz_home.here()end
            function level.name()return "l01_escape" end
            function db.actor:money()return 0 end
            local w=setmetatable({index=1,rows={},buttons={}},{__index=UILZHome})
            for i=1,15 do
                w.rows[i]={SetTextColor=noop,SetText=function(self,x)self.text=x end}
                w.buttons[i]={Show=noop,TextControl=function()return {SetText=noop} end}
            end
            w:Action(13)
            assert(w.route==1 and w.rows[2].text:find("esc_smart_terrain_1_11"))
            w:Action(1)
            assert(w.route==#r.paths and w.rows[2].text:find("jup_sim_6"))
            w:Action(2);w:Action(13)
            assert(not w.route and w.index==1 and not w.pending)
        """)

    def field(self):
        self.lua("""
            now,dist,money=0,65,5000
            GetARGB=noop
            lz_shelter={tr=tostring,hour=function()return now end}
            function lz_home.here()end
            function level.name()return "k00_marsh" end
            function db.actor:money()return money end
            function db.actor:give_money(n)money=money+n end
            relation_registry={community_relation=function()return -1000 end}
            function get_actor_true_community()return "csky" end
            function get_object_story_id()return nil end
            pos={distance_to=function()return dist end}
            function db.actor:position()return pos end
            o={id=10,position=pos,name=function()return gate end,evaluate_prior=function()return 1 end,
                target_precondition=function()return true end}
            altobj={id=11,position=pos,name=function()return alt end}
            SIMBOARD={smarts={[10]={smrt=o},[11]={smrt=altobj}},smarts_by_names={[gate]=o,[alt]=altobj},
                get_squad_target=function()return "native" end}
            simulation_objects={available_by_id={[10]=true}}
            q={id=4,common=true,current_target_id=10,current_action=1,player_id="renegade",position=pos,
                section_name=function()return "renegade_sim_squad_novice" end}
            p=lz_patrol
            p.on_game_start()
            hooks.actor_on_first_update()
            hooks.squad_on_update(q);now=1;hooks.squad_on_update(q)
            assert(p.status(level.name())==30)
            w=setmetatable({index=1,rows={},buttons={}},{__index=UILZHome})
            for i=1,15 do
                w.rows[i]={SetTextColor=noop,SetText=function(self,x)self.text=x end}
                w.buttons[i]={Show=function(self,x)self.visible=x end,TextControl=function()return {SetText=noop} end}
            end
            w:Action(13);w:Action(7)
            assert(w.point==gate and w.buttons[6].visible and not w.buttons[8].visible)
            w:Action(6)
            assert(w.buttons[7].visible and w.buttons[8].visible)
        """)

    def test_pda_payment_revalidated_and_saved(self):
        self.field()
        self.lua("""
            w:Action(8);w:Action(14)
            assert(money==5000)
            w:Action(8)
            dist=66
            w:Action(15)
            assert(money==5000 and not w.buttons[8].visible)
            dist=2
            w:Action(3);w:Action(8)
            local quote=w.quote
            w:Action(15);w:Action(15)
            assert(money==2600 and p.status(level.name())==0)
            assert(not p.order(gate,"passage",quote))
            hooks.squad_on_npc_death(q,{id=4,position=pos},{id=5})
            assert(p.status(level.name())==12)
            local d={}
            hooks.save_state(d);hooks.load_state(d)
            assert(p.field_info(gate).paid==24)
            for i=2,25 do now=i;hooks.squad_on_update(q) end
            assert(p.field_info(gate).paid==0 and p.status(level.name())==30)
        """)

    def test_native_rally_one_free_unit_and_expiry(self):
        self.field()
        self.lua("""
            w:Action(7)
            q.current_target_id,q.player_id=11,"csky"
            q.online=true
            assert(SIMBOARD:get_squad_target(q)=="native")
            q.online=false
            assert(SIMBOARD:get_squad_target(q)==o)
            assert(p.field_info(gate).call=="moving")
            local d={}
            hooks.save_state(d);hooks.load_state(d)
            q.id=5
            assert(SIMBOARD:get_squad_target(q)=="native")
            q.id,q.current_target_id=4,10
            hooks.squad_on_update(q)
            assert(p.field_info(gate).call=="arrived")
            now=19
            assert(not p.field_info(gate).call)
            IsWarfare=function()return true end
            assert(not p.field_info(gate).here)
        """)

    def test_expired_quote_and_transit_without_capture(self):
        self.field()
        self.lua("""
            w:Action(8)
            now=5
            w:Action(15)
            assert(money==5000 and not p.field_info(gate).owner)
            local k="mar_smart_terrain_8_9"
            o.name=function()return k end
            hooks.squad_on_update(q);now=7;hooks.squad_on_update(q)
            assert(not p.report(k).owner)
        """)

    def depot(self):
        self.lua("""
            local i=lz_industry
            ind=i.enable(s,1,100000,20)
            i.plant(s,"csky",gate)
            i.site(s,gate,"raw",18,90,2)
            e=lz_enterprise.enable(s,50000,{})
            d.enable(s,gate)
            a=s.facility
            home=lz_home.sites[1].id
            dest=lz_home.sites[2].id
            for _,id in ipairs({home,dest}) do assert(lz_enterprise.key(s,id,true)) end
            u=ind.player
            b=d.bin(s,home)
            function cmd(k,arg)return i.command(s,ind.next_id,"csky",k,arg) end
            function step(hour)jump(hour);lz_home_shop.tick(s);d.tick(s) end
            u.parts=2
            assert(cmd("install",home))
        """)

    def test_collector_reserved_and_cancelled(self):
        self.depot()
        self.lua("""
            local p=s.posts[gate]
            local old=u.cash
            assert(cmd("hire",home))
            assert(not cmd("hire",dest) and not cmd("gather",gate))
            assert(p.stock==8 and u.cash==old-350)
            a.locked=true
            step(12);assert(a.collector and b.raw==0)
            step(36);assert(not a.collector and b.raw==0 and p.stock==10)
            a.locked=false
            assert(cmd("hire",home))
            step(48);step(48)
            assert(b.raw==2 and p.stock==8 and u.cash==old-700)
        """)

    def test_weekly_fuel_is_paid_from_prior_sales_and_requires_open_route(self):
        self.depot()
        self.lua("""
            assert(cmd("generator") and cmd("fuel_order") and cmd("fuel_order"))
            assert(a.fuel==10 and a.supplier==900)
            local total=s.workshop+ind.sellers
            a.locked=true
            step(168)
            a.locked=false
            step(169)
            assert(a.fuel==10 and a.restocked==0)
            ind.link=false
            step(336);assert(a.fuel==10)
            ind.link=true
            step(504);step(504)
            assert(a.fuel==12 and a.restocked==2 and a.supplier==0)
            assert(s.workshop+ind.sellers==total and ind.sellers==900)
        """)

    def test_queue_fuel_and_hq_refund(self):
        self.depot()
        self.lua("""
            local w=e.home
            b.raw=10
            assert(not cmd("batch","ammo") and cmd("generator"))
            assert(not cmd("batch","ammo") and cmd("fuel_order"))
            local old=u.cash
            assert(cmd("queue",{item="ammo",n=3,contract=false}))
            step(6);step(6)
            assert(w.power==5 and a.escrow==200 and w.job and b.raw==8)
            assert(cmd("stop") and not cmd("stop") and u.cash==old-100)
            step(18);assert(b.ammo==2 and w.power==5)
            local f=s.teams.csky
            f.ammo=0
            local cash=f.cash
            local q=d.quote(s,"csky","ammo",1)
            assert(q.price==1800 and q.cost==669 and q.margin==1131)
            assert(cmd("contract","ammo") and f.cash==cash-1800)
            a.locked=true
            step(30);assert(w.job and f.cash==cash-1800)
            step(54);assert(not w.job and f.cash==cash and b.ammo==4)
            a.locked=false
            assert(cmd("contract","ammo"))
            step(66);assert(u.cash==old-300+1800 and f.ammo==2)
            step(96);assert(w.power==3 and w.wear==3)
        """)

    def test_insurance_and_delivery_exactly_once(self):
        self.depot()
        self.lua("""
            b.ammo=4
            local o={from=home,to=dest,item="ammo",n=2,insured=true}
            local buyer=d.bin(s,dest)
            local cash=u.cash+e.market.cash+s.workshop
            local seq=ind.next_id
            assert(cmd("ship",o) and not cmd("ship",o))
            assert(not lz_industry.command(s,seq,"csky","ship",o))
            assert(b.ammo==2 and buyer.ammo==0)
            step(24);step(24)
            assert(buyer.ammo==2 and e.market.cash==50000 and not a.ship)
            assert(cmd("ship",o))
            a.locked=true
            step(48);assert(a.ship)
            step(72);step(96)
            assert(a.claims==1232 and a.loss==1 and buyer.ammo==2 and b.ammo==0)
            assert(u.cash+e.market.cash+s.workshop==cash)
            assert(not cmd("ship",o))
        """)

    def test_an_unrelated_road_does_not_close_the_workshop(self):
        self.depot()
        self.lua("""
            a.cuts={[dest]=true}
            assert(cmd("generator") and cmd("fuel_order") and cmd("hire",home))
            step(12)
            assert(b.raw==2)
            assert(not cmd("ship",{from=home,to=dest,item="raw",n=1,insured=false}))
            assert(cmd("batch","ammo") and b.raw==0)
            step(24)
            assert(b.ammo==2 and not a.ship)
        """)

    def test_native_pda_and_local_stash(self):
        self.lua("""
            local t,here=0,1
            local saved={lz_homes={version=1,entries={}}}
            for i=1,2 do saved.lz_homes.entries[lz_home.sites[i].id]={owned=true,
                a={x=0,y=0,z=0},b={x=4,y=0,z=4},box={id=i,name="home"..i}} end
            lz_home.load_state(saved)
            function lz_home.here()return here end
            lz_shelter={hour=function()return t end,box=function()return 77 end,tr=tostring}
            local cash=60000
            db.actor={money=function()return cash end,give_money=function(_,n)cash=cash+n end}
            local a=lz_base
            a.on_game_start()
            local function action(op,k)
                local q=a.quote(1,k or 1,2,op)
                assert(q and a.confirm(q) and not a.confirm(q),op)
            end
            local old=a.quote(1,1,2,"install")
            here=2;assert(not a.confirm(old));here=1
            action("install")
            assert(cash==46880)
            action("generator");action("refuel");action("hire")
            t=12
            action("batch")
            t=24
            assert(a.view(1,1,2).box.ammo==2)
            local ok=false
            function alife_create(k,o,attach)assert(k=="ammo_9x18_fmj" and o==77 and attach);return ok end
            assert(not a.confirm(a.quote(1,1,2,"redeem")))
            assert(a.view(1,1,2).box.ammo==2)
            ok=true
            action("redeem")
            action("insured")
            local data={}
            hooks.save_state(data);hooks.load_state(data)
            t=48;here=2
            assert(a.view(2,1,1).box.ammo==1 and a.view(2,1,1).other)
            local w={index=2,production={op=1,k=1}}
            lz_base_pda.draw(w,noop,noop)
            assert(w.production.dest==1)
        """)

    @unittest.skipUnless(os.getenv('LZ_GAME'),'needs game configs')
    def test_verified_waypoints_and_labels(self):
        cfg=Path(os.environ['LZ_GAME'])/'configs'
        terrain=parse(cfg/'misc/simulation_objects_props.ltx')
        for k,r in self.vm.globals().r.points.items():
            row=terrain[k]
            kind=row['_parents'][0]
            if r.transit:
                self.assertIn(kind,('default_lair','weak_lair'))
                self.assertEqual(lookup(terrain,k,'territory'),'1')
            else:
                self.assertIn(kind,('default_resource','default_territory'))
            self.assertFalse(self.vm.globals().lz_enterprise.protected(k))
            self.assertEqual(row['sim_avail'],'true')
            self.assertNotEqual(row.get('base'),'1')
            self.assertNotIn(k,sim.lab.BASES.values())
            for side in r.keys():
                if side not in ('map','transit'):
                    self.assertEqual(lookup(terrain,k,side),'1')
        labels=ET.parse(ROOT/'mod/gamedata/configs/text/rus/st_lz_home.xml')
        names={v.attrib['id'] for v in labels.iter('string')}
        for i in range(1,len(self.vm.globals().r.paths)+1):
            self.assertIn('st_lz_home_path'+str(i),names)
        for k,r in self.vm.globals().r.points.items():
            self.assertIn('st_lz_home_region_'+r.map,names)
        for k in sim.ORIGINS:
            self.assertIn('st_lz_home_side_'+k,names)
        for k in ('goods','claim','level','refuel','insured','queue','raw','delta'):
            self.assertIn('st_lz_home_prod_'+k,names)


@unittest.skipUnless(os.getenv('LZ_GAME'),'needs game configs')
class Full(unittest.TestCase):
    def test_coupled_front_and_new_runtime(self):
        data=sim.inputs(Path(os.environ['LZ_GAME']))
        opts=dict(front='raid',bypass=True,house=3,power=True,gear=False)
        x=sim.run(data,**opts)
        self.assertEqual(x,sim.run(data,checkpoint=True,**opts))
        r=x[0]
        self.assertGreater(r['batches'],6)
        self.assertTrue(r['visits'] and r['detours'] and r['fights'] and r['hire'])
        a=sim.run(data,front='raid',pace=6)[0]
        b=sim.run(data,front='raid',pace=6,bypass=True)[0]
        self.assertGreater(a['expenses'],b['expenses'])
        self.assertGreater(a['emergency'],b['emergency'])
