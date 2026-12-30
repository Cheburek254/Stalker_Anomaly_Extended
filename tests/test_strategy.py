import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import campaign as sim


class Strategy(unittest.TestCase):
    def setUp(self):
        self.vm=sim.engine()
        self.lua=self.vm.execute
        self.lua("""
            f=lz_factions
            h=lz_strategy
            s=f.new(lz_supply.new(0))
            gate="mar_smart_terrain_8_8"
            a,b="csky","renegade"
            home=f.add_team(s,a,"base",50000)
            enemy=f.add_team(s,b,"fort",50000)
            assert(f.add_post(s,gate,"perimeter",b,10,0,{csky=true,renegade=true}))
            f.hostile(s,a,b,true)
            p=s.posts[gate]
            lz_roads.enable(s)
            t=h.enable(s)
            function jump(n)assert(f.advance(s,n))end
        """)

    def test_scout_then_attack_and_expiry(self):
        self.lua("""
            q=f.add_squad(s,"advance",a,9)
            r=f.add_squad(s,"scout",a,7)
            local before=home.cash
            jump(6)
            assert(q.mission==gate and not p.attacker and r.action=="work")
            assert(before+home.job-home.cash==home.sortie and home.ammo==11)
            jump(12)
            local v=h.intel(s,a,gate)
            assert(v.owner==b and v.power==0 and v.source=="scout")
            assert(t.scouts==1 and not q.mission)
            jump(24)
            assert(p.owner==a and p.changes==1 and t.attacks==1)
            assert(v.owner==b)
            jump(30)
            assert(not h.intel(s,a,gate) and t.scouts==1)
        """)

    def test_mission_handoff_reserve_and_truce(self):
        self.lua("""
            q=f.add_squad(s,"one",a,7)
            home.cash=home.reserve
            jump(6)
            assert(q.action=="work" and not q.mission)
            home.cash=home.reserve+10000
            jump(12)
            assert(q.mission and q.trips==1)
            assert(lz_world.handoff(q,true))
            jump(30)
            assert(not h.intel(s,a,gate) and q.trips==1 and q.mission)
            assert(lz_world.handoff(q,false))
            jump(36)
            assert(h.intel(s,a,gate))
            jump(48)
            assert(p.attacker)
            assert(f.broker(s,a,b,"truce",48))
            jump(66)
            assert(not p.attacker and not q.mission and p.changes==0)
        """)

    def test_support_arrives_before_combat_and_is_not_permanent(self):
        self.lua("""
            g=f.add_squad(s,"guard",b,5)
            q=f.add_squad(s,"back",b,6)
            x=f.add_squad(s,"attack",a,8)
            g.post,g.action,p.guard=gate,"guard",g.id
            x.post,x.action,p.attacker=gate,"travel",x.id
            x.online=true
            jump(6)
            assert(q.mission==gate and q.eta==12 and t.arrivals==0 and q.trips==1)
            x.online=false
            q.online=true
            jump(12)
            assert(t.assists==0 and x.wounds==0)
            assert(p.attacker and t.arrivals==0)
            q.online=false
            jump(18)
            assert(t.arrivals==1 and t.assists==1 and x.wounds==1 and not p.attacker)
            assert(q.power==6 and g.power==5)
            jump(30)
            assert(not p.support and not q.mission)
        """)

    def test_support_can_replace_vacated_guard(self):
        self.lua("""
            g=f.add_squad(s,"guard",b,6)
            q=f.add_squad(s,"back",b,7)
            g.post,g.action,p.guard=gate,"guard",g.id
            lz_roads.battle(s,gate)
            jump(6)
            g.fatigue=6
            jump(12)
            assert(t.holds==1 and p.guard==q.id and not q.mission and not p.support)
            assert(f.staffed(s,gate) and t.arrivals==1)
        """)

    def test_finite_stock_and_reserve(self):
        self.lua("""
            assert(f.kitchen(s,a,2,450))
            home.depot={ammo=1,meds=1}
            home.cash,home.ammo,home.meds=home.reserve,0,0
            h.restock(home);h.restock(home)
            assert(home.meds==1 and home.ammo==0 and home.kitchen.till==1300)
            home.cash=home.reserve+900
            h.restock(home);h.restock(home)
            assert(home.ammo==1 and home.cash==home.reserve and home.kitchen.till==2200)
        """)

    def test_local_order_and_corridor_cannot_duplicate(self):
        self.lua("""
            local u=lz_industry.enable(s,1,h.fee-1,2).player
            local old=enemy.cash
            local function order(seq,op,here)return h.intervene(s,seq,a,gate,op,here)end
            assert(not order(1,"report","base") and not order(1,"rally",gate))
            assert(order(1,"report",gate) and not order(1,"report",gate))
            assert(order(2,"rally",gate) and not order(3,"rally",gate))
            assert(not order(3,"passage",gate) and enemy.cash==old)
            u.cash=h.fee*2
            assert(order(3,"passage",gate))
            assert(not order(3,"passage",gate) and not order(4,"passage",gate))
            assert(u.cash==h.fee and enemy.cash==old+h.fee and t.spent==h.fee)
            assert(f.passable(s,a,gate))
            lz_roads.battle(s,gate)
            assert(not f.transit_open(s,a,gate))
            p.controlled_until=48
            jump(24)
            assert(not f.passable(s,a,gate) and not order(4,"passage",gate))
        """)

    def test_rally_changes_target_without_guaranteeing_attack(self):
        self.lua("""
            q=f.add_squad(s,"lead",a,5)
            g=f.add_squad(s,"def",b,8)
            g.post,g.action,p.guard=gate,"guard",g.id
            assert(h.intervene(s,1,a,gate,"report",gate))
            assert(not h.plan(s,home,q,p,10))
            assert(h.intervene(s,2,a,gate,"rally",gate))
            assert(h.plan(s,home,q,p,10).action=="occupy")
            home.ammo=1
            assert(not h.plan(s,home,q,p,10))
            assert(f.broker(s,a,b,"truce",18))
            home.ammo=10
            assert(not h.plan(s,home,q,p,10))
        """)


@unittest.skipUnless(os.getenv('LZ_GAME'),'needs game configs')
class Campaign(unittest.TestCase):
    def test_restart_and_roster(self):
        data=sim.inputs(Path(os.environ['LZ_GAME']))
        opts=dict(origin="csky",strategy="passage",front="raid",bypass=True,house=3,power=True,gear=False)
        x=sim.run(data,**opts)
        self.assertEqual(x,sim.run(data,checkpoint=True,**opts))
        r,h=x
        self.assertEqual((r['units'],r['posts'],r['reports']),(48,18,14))
        self.assertGreater(r['passages'],0)
        self.assertGreater(r['scouts'],h[34]['scouts'])
        self.assertTrue(r['assists'] and r['changes'] and r['holds'])
        self.assertEqual(r['spent'],2400*r['passages'])
