import os
from pathlib import Path
import unittest
import test_front

sim=test_front.sim


class Orders(unittest.TestCase):
    def setUp(self):
        self.fixture=test_front.Front()
        self.fixture.setUp()
        self.lua=self.fixture.lua
        self.lua("""
            op=lz_operations
            j=lz_jobs
            side="csky"
            enemy="renegade"
            i=lz_industry
            ind=i.enable(s,1,100000,20)
            i.plant(s,side,gate)
            i.site(s,gate,"raw",18,90,2)
            e=lz_enterprise.enable(s,50000,{})
            lz_strategy.enable(s)
            op.enable(s)
            b=s.orders
            p=s.posts[gate]
            team=s.teams.csky
            function find(kind,tag,k)
                for _,v in ipairs(op.list(s,tag or side)) do
                    if v.kind==kind and v.post==(k or gate) then return v end
                end
            end
            function guard(tag,k)
                local g=f.add_squad(s,"unit"..k,tag,8)
                g.action,g.post,g.fed="guard",k,true
                local point=s.posts[k]
                point.owner,point.guard=tag,g.id
                return g
            end
            function take(kind)
                local t=assert(find(kind),kind)
                assert(op.take(s,side,t))
                return t.id
            end
        """)

    def test_scout_payment_reserve_and_replay(self):
        self.lua("""
            p.owner=enemy
            local cash=team.cash
            local t=find("scout")
            assert(t and not find("capture"))
            t.reward=1
            assert(not op.take(s,side,t))
            local id=take("scout")
            assert(not op.act(s,side,id,alt))
            assert(b.escrow+team.cash==cash and team.cash>=team.reserve)
            assert(op.act(s,side,id,gate))
            assert(lz_strategy.intel(s,side,gate))
            assert(not op.act(s,side,id,gate,true))
            assert(not j.collect(b,id,side,0,function()return false end))
            local paid=0
            local function pay(n)paid=paid+n;return true end
            assert(j.collect(b,id,side,1,pay))
            assert(not j.collect(b,id,side,1,pay))
            assert(b.paid==paid and team.cash+paid==cash and not find("scout"))
        """)

    def test_budget_and_urgency_and_cancellation(self):
        self.lua("""
            p.owner=enemy
            local a=find("scout")
            r.battle(s,gate)
            local u=find("scout")
            assert(u.reward>a.reward and u.until_hour<a.until_hour)
            assert(not op.take(s,side,a))
            team.cash=team.reserve+100
            assert(not find("scout"))
            team.cash=team.reserve+12000
            local t=find("scout")
            assert(t.reward==6000 and op.take(s,side,t))
            assert(op.act(s,side,t.id,gate,true))
            assert(team.cash==team.reserve+12000 and not b.active and not op.take(s,side,t))
        """)

    def test_capture_requires_real_guard(self):
        self.lua("""
            p.owner=enemy
            assert(lz_strategy.observe(s,side,gate,"patrol"))
            assert(not find("capture"))
            local x=f.add_squad(s,"assault",side,8)
            x.fed=true
            guard(enemy,gate)
            local id=take("capture")
            local ammo=team.ammo
            assert(op.act(s,side,id,gate) and not b.active.ready)
            assert(team.ammo==ammo-3 and p.attacker==x.id)
            assert(f.advance(s,6))
            assert(not op.act(s,side,id,gate))
            assert(f.advance(s,12))
            assert(p.guard==x.id and p.owner==side)
            assert(op.act(s,side,id,gate) and b.active.ready)
        """)

    def test_defence_lost_during_absence_and_expiry(self):
        self.lua("""
            guard(side,gate)
            assert(not find("defend"))
            r.battle(s,gate)
            local id=take("defend")
            assert(op.act(s,side,id,gate))
            p.owner=enemy
            jump(6);op.tick(s)
            assert(not b.active and b.log[1].result=="lost")
            local before=team.cash
            jump(24)
            id=take("scout")
            jump(b.active.until_hour);op.tick(s);op.tick(s)
            assert(team.cash==before and not b.active and b.failed==2)
        """)

    def test_evacuation_requires_destination_and_handoff(self):
        self.lua("""
            local q=guard(side,gate)
            r.battle(s,gate)
            local id=take("evac")
            assert(op.act(s,side,id,gate))
            assert(not p.guard and q.rescue==id and not q.post)
            assert(not op.act(s,side,id,alt))
            q.online=true
            jump(6)
            assert(not op.act(s,side,id,alt))
            q.online=false
            assert(op.act(s,side,id,alt) and b.active.ready)
            assert(not q.rescue and q.action=="return")
        """)

    def test_delivery_matches_manifest_and_return_refunds(self):
        self.lua("""
            r.transit(s)
            local ship=link.ship
            local id=take("escort")
            assert(op.act(s,side,id,gate))
            jump(6)
            assert(not op.act(s,side,id,alt))
            assert(lz_supply.route(m,ship,"return"))
            link.ship=nil
            r.transit(s)
            assert(lz_supply.route(m,link.ship,"arrive"))
            op.tick(s)
            assert(not b.active and b.failed==1 and b.paid==0)
        """)

    def test_real_arrival_and_pay(self):
        self.lua("""
            r.transit(s)
            local id=take("escort")
            assert(op.act(s,side,id,gate))
            jump(6);r.transit(s);op.tick(s)
            assert(not op.act(s,side,id,gate))
            assert(op.act(s,side,id,alt) and b.active.ready)
        """)

    def test_negotiation_and_truce_expiry(self):
        self.lua("""
            p.owner=enemy
            r.battle(s,gate)
            local id=take("truce")
            assert(op.act(s,side,id,gate) and not op.act(s,side,id,gate))
            jump(6)
            assert(op.act(s,side,id,gate) and b.active.ready)
            assert(s.pacts["csky|renegade"].expires==42)
            assert(f.advance(s,42) and not next(s.pacts))
        """)

    def test_sabotage_only_producing_site_and_no_stock_duplication(self):
        self.lua("""
            local gas="val_smart_terrain_9_4"
            assert(f.add_post(s,gas,"perimeter","bandit",8,0,{bandit=true,dolg=true}))
            i.plant(s,"bandit")
            local a=lz_enterprise.register(s,gas,5)
            assert(not find("sabotage","dolg",gas))
            guard("bandit",gas)
            a.reserved=true
            assert(not find("sabotage","dolg",gas))
            a.reserved=false
            jump(6)
            local t=assert(find("sabotage","dolg",gas))
            assert(op.take(s,"dolg",t) and op.act(s,"dolg",t.id,gas))
            jump(24);lz_enterprise.tick(s)
            assert(a.stock==5 and a.made==0)
            jump(48);lz_enterprise.tick(s)
            assert(a.stock==4 and a.made==1)
        """)

    def test_native_board_and_pending_cash_after_save(self):
        self.fixture.field()
        self.lua("""
            local d=lz_dispatch
            w:Action(13);w:Action(5)
            assert(w.orders and w.orders.ticket)
            local offer=w.orders.ticket
            w:Action(6)
            assert(w.orders.active)
            w:Action(10);w:Action(15)
            assert(not d.board().active)
            assert(not d.command("take",offer))
            local target
            for _,x in ipairs(d.board().items) do if x.post==alt then target=x end end
            assert(target and d.command("take",target) and d.command("act",target))
            local saved={}
            hooks.save_state(saved);hooks.load_state({})
            assert(not d.board().active)
            hooks.load_state(saved)
            local t=d.board().active
            assert(t and t.ready)
            assert(d.command("collect",t) and not d.command("collect",t))
            assert(money==5000+t.reward)
        """)

    def test_native_capture_tracks_assigned_squad(self):
        self.fixture.field()
        self.lua("""
            local d=lz_dispatch
            local function offer()
                for _,v in ipairs(d.board().items) do
                    if v.post==gate and v.kind=="capture" then return v end
                end
            end
            assert(not offer())
            q.player_id,q.current_target_id="csky",11
            function alife_object(id)if id==q.id then return q end end
            hooks.squad_on_update(q)
            local t=assert(offer())
            assert(t.target==4 and d.command("take",t) and d.command("act",t))
            assert(SIMBOARD:get_squad_target(q)==o)
            now=2
            assert(not d.command("act",t))
            q.current_target_id=10
            now=4;hooks.squad_on_update(q)
            now=5;hooks.squad_on_update(q)
            assert(d.command("act",t) and d.command("collect",t))
        """)

    def test_native_evacuation_requires_same_surviving_squad(self):
        self.fixture.field()
        self.lua("""
            local d=lz_dispatch
            q.player_id="csky"
            function alife_object(id)if id==4 then return q end end
            hooks.squad_on_update(q)
            hooks.squad_on_npc_death(q,{id=52,position=pos},{id=47})
            local t
            for _,v in ipairs(d.board().items) do
                if v.kind=="evac" then t=v end
            end
            assert(t and t.dest==alt and d.command("take",t))
            assert(d.command("act",t))
            q.id,q.current_target_id=5,11
            hooks.squad_on_update(q)
            assert(not d.command("act",t))
            q.id=4
            hooks.squad_on_update(q)
            assert(d.command("act",t))
        """)

    def test_native_truce_is_local_and_breakable(self):
        self.fixture.field()
        self.lua("""
            local d=lz_dispatch
            hooks.squad_on_npc_death(q,{id=10,position=pos},{id=20})
            local t
            for _,x in ipairs(d.board().items) do if x.kind=="truce" then t=x end end
            assert(t and d.command("take",t) and d.command("act",t))
            now=2
            assert(d.command("act",t))
            assert(p.status(level.name())==12 and not p.field_info(gate).passage)
            hooks.squad_on_npc_death(q,{id=10,position=pos},{id=20})
            assert(p.status(level.name())==30)
        """)


@unittest.skipUnless(os.getenv('LZ_GAME'),'needs game configs')
class Full(unittest.TestCase):
    def test_contract_ledger_and_checkpoint(self):
        data=sim.inputs(Path(os.environ['LZ_GAME']))
        opts=dict(origin="csky",sector="k00_marsh",front="raid",bypass=True,house=3,power=True,
                  gear=False,strategy="observe",allocate=.2,contracts="highest")
        x=sim.run(data,**opts)
        self.assertEqual(x,sim.run(data,checkpoint=True,**opts))
        r,h=x
        self.assertGreater(r['done'],0)
        self.assertEqual(h[-1]['payout'],r['payout'])
        self.assertEqual(r['jobs']+r['failed']+bool(r['pending']),147)
