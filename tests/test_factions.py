"""Headquarters, platoon and economy tests. No UI, game loop or engine callbacks."""
from pathlib import Path
import os
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import faction_lab as lab

GAME=os.getenv('LZ_GAME')

class Factions(unittest.TestCase):
    def setUp(self):
        self.vm=lab.engine(*lab.MODULES)
        self.run_lua=self.vm.execute
        self.run_lua("""
            h=lz_factions
            m=lz_supply
            w=lz_world
            function start(power,enemy)
                s=h.new(m.new(0))
                a=h.add_team(s,"csky","camp",50000)
                b=h.add_team(s,"renegade","haven",50000)
                x=h.add_squad(s,"patrol","csky",power)
                y=h.add_squad(s,"watch","renegade",enemy)
                h.hostile(s,a.id,b.id,true)
                access={csky=true,renegade=true}
                assert(h.add_post(s,"jetty","perimeter","renegade",7,20,access))
                p=s.posts.jetty
            end
            function step(n) assert(h.advance(s,n)) end
            function pact(kind,t) return h.broker(s,a.id,b.id,kind,t,"jetty") end
            function road()
                m.add_shop(s.market,"supplier","l01_escape",2500)
                m.add_shop(s.market,"clinic","k00_marsh",5000)
                local good={target=10,ask=1,bid=.2,base=1000}
                m.add_item(s.market,"supplier","bandage",good,10)
                m.add_item(s.market,"clinic","bandage",good,1)
                h.lane(s,"route","csky","jetty","supplier","clinic","bandage",10,0)
                source=s.market.shops.supplier
                dest=s.market.shops.clinic
                link=s.lanes.route
            end
            function copy(t)
                local r={}
                for k,v in pairs(t) do r[k]=type(v)=="table" and copy(v) or v end
                return r
            end
            function same(t,u)
                if type(t)~="table" then return t==u end
                for k,v in pairs(t) do if not same(v,u[k]) then return false end end
                for k in pairs(u) do if t[k]==nil then return false end end
                return true
            end
            start(9,5)
        """)

    def test_base_home_and_unapproved_sites(self):
        self.run_lua("""
            for _,kind in ipairs({"base","quest","home","hub","unknown"}) do
                assert(not h.add_post(s,"place",kind,a.id,100,100,access))
            end
            assert(not h.add_post(s,"camp","perimeter",b.id,100,100,access))
            assert(not h.add_post(s,"haven","perimeter",a.id,100,100,access))
            assert(not h.add_post(s,"jetty","perimeter",a.id,100,100,access))
            step(168)
            assert(s.bases.camp==a.id and s.bases.haven==b.id)
        """)

    def test_takeover_and_cooldown(self):
        self.run_lua("""
            step(6)
            assert(x.action=="travel" and p.owner==b.id and x.wallet==a.sortie)
            step(12)
            assert(p.owner==b.id and p.attacker==x.id and x.progress==1 and y.wounds==1)
            step(18)
            assert(p.changes==1 and p.owner==a.id and p.guard==x.id and p.lock==42)
            assert(h.passable(s,a.id,p.id) and not h.passable(s,b.id,p.id))
            step(24)
            assert(y.wounds==0 and b.meds==1 and x.load==1)
            step(36)
            assert(not p.attacker and p.changes==1)
        """)

    def test_defender_wins_tie_and_post_remains(self):
        self.run_lua("""
            start(6,5)
            step(12)
            assert(p.owner==b.id and not p.attacker and x.wounds==1)
            assert(x.action=="return" and y.action=="guard")
        """)

    def test_no_attack_when_reserves_low_or_insufficient_ammo(self):
        self.run_lua("""
            a.cash=a.reserve+a.sortie-1
            step(6)
            assert(x.trips==0 and x.action=="work" and a.earned==a.job)
            a.ammo=2
            a.raw=0
            step(12)
            assert(x.trips==0 and p.owner==b.id)
            a.ammo=3
            step(18)
            assert(x.trips==1 and a.ammo==0)
        """)

    def test_truce_expiry_and_stale_witness(self):
        self.run_lua("""
            assert(not pact("truce",73) and not pact("truce",0))
            local t=pact("truce",72)
            assert(t and not pact("truce",24))
            assert(not h.violation(s,a.id,b.id,t,"nobody"))
            step(71)
            assert(h.passable(s,a.id,p.id) and p.owner==b.id and not p.attacker)
            step(72)
            assert(not h.passable(s,a.id,p.id))
            local next_id=pact("truce",6)
            assert(not h.violation(s,a.id,b.id,t,y.id))
            assert(h.violation(s,b.id,a.id,next_id,y.id))
            assert(not h.violation(s,b.id,a.id,next_id,y.id))
        """)

    def test_truce_between_ticks_discards_capture_progress(self):
        self.run_lua("""
            step(12)
            assert(x.progress==1)
            step(13)
            assert(pact("truce",2))
            assert(x.action=="return" and not p.attacker)
            step(18)
            assert(p.owner==b.id and p.changes==0)
        """)

    def test_online_actor_is_not_resolved_offline(self):
        self.run_lua("""
            step(6)
            local snapshot=copy(y)
            assert(w.handoff(y,true))
            assert(not h.add_squad(s,y.id,y.side,5))
            step(18)
            assert(p.owner==b.id and y.wounds==0 and x.progress==0)
            assert(pact("truce",12))
            assert(w.handoff(y,false) and same(y,snapshot))
            step(24)
            assert(p.owner==b.id and not p.attacker)
        """)

    def test_cargo_stalls_then_resumes(self):
        self.run_lua("""
            road()
            local t=pact("corridor",8)
            step(6)
            assert(x.action=="escort" and link.escort==x.id)
            assert(source.goods.bandage.stock==6 and dest.goods.bandage.stock==1)
            local id=link.route
            step(12)
            assert(s.market.routes[id].status=="delayed" and x.action=="wait_convoy")
            assert(pact("truce",24))
            step(18)
            assert(link.delivered==4 and dest.goods.bandage.stock==5)
            assert(not m.route(s.market,id,"arrive") and p.owner==b.id)
            assert(source.cash+dest.cash==7500)
        """)

    def test_owner_without_guard_cannot_permanently_block(self):
        self.run_lua("""
            a.cash=0;b.cash=0;a.client=0;b.client=0
            step(17)
            assert(not h.passable(s,a.id,p.id))
            step(18)
            assert(h.passable(s,a.id,p.id) and not h.staffed(s,p.id))
            assert(p.owner==b.id and p.changes==0)
            b.cash=20000
            step(30)
            assert(h.staffed(s,p.id) and not h.passable(s,a.id,p.id))
        """)

    def test_guard_fee_once_only_from_open_invoice(self):
        self.run_lua("""
            road()
            h.add_squad(s,"escort",a.id,3)
            step(24)
            assert(p.owner==a.id and link.route)
            local initial=source.cash+dest.cash+link.invoice
            local invoice=link.invoice
            step(30)
            assert(a.tolls==math.floor(invoice/10))
            assert(initial==source.cash+dest.cash+a.tolls)
            step(30)
            assert(a.tolls==math.floor(invoice/10))
        """)

    def test_blockade_returns_goods_and_refunds_cash(self):
        self.run_lua("""
            road()
            assert(pact("corridor",10))
            step(6)
            local id=link.route
            assert(not h.violation(s,a.id,b.id,1,x.id))
            step(30)
            assert(s.market.routes[id].status=="return")
            assert(link.delivered==0 and source.goods.bandage.stock==10)
            assert(source.cash==2500 and dest.cash==5000 and dest.goods.bandage.incoming==0)
        """)

    def test_cash_materials_salary_and_production(self):
        self.run_lua("""
            h.hostile(s,a.id,b.id,false)
            a.food=0
            local initial=a.cash+a.client+x.wallet
            local raw=a.raw
            step(24)
            assert(a.wages==a.pay and a.craft>0 and a.food>=0)
            assert(a.cash+a.client+x.wallet+a.craft==initial)
            assert(raw-a.raw==2*a.craft/300)
            assert(s.workshop==a.craft+b.craft)
            assert(a.client==50000-a.earned)
        """)

    def test_player_relief_and_shop_purchase(self):
        self.run_lua("""
            road()
            a.meds=0;a.raw=0;a.food=0
            local before=a.cash
            assert(not h.relief(s,1,a.id,"food",2,1))
            local payment,units=h.relief(s,1,a.id,"food",2,2)
            assert(payment==1300 and units==-2 and a.food==2 and a.cash==before-1300)
            assert(not h.relief(s,1,a.id,"food",2,2))
            h.supplier(s,a.id,"clinic","bandage","meds")
            local total=a.cash+dest.cash
            step(6)
            assert(a.meds==1 and dest.goods.bandage.stock==0 and a.food==1)
            assert(a.cash+dest.cash+x.wallet==total)
        """)

    def test_salary_arrears_block_new_attacks(self):
        self.run_lua("""
            a.cash=0;a.client=0
            step(48)
            assert(x.missed==2 and x.wallet==0 and x.trips==0)
            a.cash=50000
            step(66)
            assert(x.trips==0)
            step(72)
            assert(x.missed==0 and a.wages==a.pay*3 and x.trips==1)
        """)

    def test_finite_kitchen_barter_and_no_double_job(self):
        self.run_lua("""
            a.food=0;a.raw=0;a.cash=0
            assert(h.kitchen(s,a.id,2,450))
            assert(not h.kitchen(s,a.id,2000,450))
            step(6)
            assert(x.action=="kitchen" and a.earned==0 and a.food==1)
            assert(a.kitchen.stock==0 and x.meals==1 and a.kitchen.barter==2)
            step(12)
            assert(a.earned==a.job and a.food==0 and x.meals==2)
            step(24)
            assert(not x.fed and x.action=="rest")
        """)

    def test_rear_supply_respects_protected_budget(self):
        self.run_lua("""
            a.food=0;a.raw=0;a.cash=a.reserve+450
            assert(h.kitchen(s,a.id,5,450))
            step(6)
            assert(a.kitchen.bought==1 and a.kitchen.stock==4)
            assert(a.kitchen.till==450 and a.cash==a.reserve+a.job)
        """)

    def test_sleep_reload_and_no_duplicate_resolution(self):
        self.run_lua("""
            road()
            pact("corridor",10)
            step(12)
            local saved=copy(s)
            step(168)
            local endstate=s
            s=saved
            for i=13,168 do step(i) end
            assert(same(s,endstate))
            step(168)
            assert(same(s,endstate) and not h.advance(s,167))
        """)

@unittest.skipUnless(GAME,"Set LZ_GAME to unpacked Anomaly 1.5.3")
class Data(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vm=lab.engine(*lab.MODULES)
        cls.facts=lab.catalog(Path(GAME))
        cls.world=lab.read_world(Path(GAME))

    def test_production_map_and_economic_outcomes(self):
        runs={k:lab.run(self.vm,self.facts,self.world,k) for k in ('conflict','truce','corridor','poor')}
        war,peace,path,poor=(runs[k] for k in ('conflict','truce','corridor','poor'))
        self.assertEqual(len(lab.BASES),12)
        self.assertEqual((war[3]['owner'],peace[3]['owner']),('csky','renegade'))
        self.assertEqual((war[3]['delivered'],peace[3]['delivered'],path[3]['delivered']),(0,2,2))
        self.assertEqual(path[3]['owner'],'csky')
        self.assertEqual(war[5]['delivered'],3)
        self.assertGreater(poor[5]['price'],war[5]['price'])
        self.assertFalse(any(row['opened'] for row in poor[:6]))

    def test_all_teams_six_weeks(self):
        s=lab.setup(self.vm,self.facts,self.world,stress=True)
        h=self.vm.globals().lz_factions
        def money():
            return (sum(f.cash+f.client+f.kitchen.till for f in s.teams.values())+s.workshop
                    +sum(q.wallet for q in s.squads.values())
                    +sum(shop.cash+sum(d.budget for d in shop.demand.values()) for shop in s.market.shops.values())
                    +sum(route.escrow for route in s.market.routes.values()))
        initial=money()
        self.assertTrue(h.advance(s,42*24))
        self.assertEqual(initial,money())
        self.assertEqual(len(list(s.squads)),15)
        self.assertLessEqual(len(s.history),128)
        for f in s.teams.values():
            self.assertGreaterEqual(min(f.cash,f.food,f.ammo,f.meds,f.raw,f.client),0)
            self.assertEqual(f.kitchen.stock+f.kitchen.bought+f.kitchen.barter,300)
        self.assertTrue(all(q.fed for q in s.squads.values()))

    def test_isolated_kitchens_and_fixed_vs_per_squad_contracts(self):
        def result(kitchens,per_unit):
            return lab.stress_test(self.vm,self.facts,self.world,kitchens,per_unit)
        no_supply,fixed,scaled=result(False,False),result(True,False),result(True,True)
        same_total=lab.stress_test(self.vm,self.facts,self.world,True,True,64000)
        self.assertEqual(fixed['fund'],same_total['fund'])
        self.assertEqual((fixed['days'][-1]['missed'],same_total['days'][-1]['missed']),(74,4))
        self.assertEqual(no_supply['days'][-1]['hungry'],15)
        self.assertEqual(fixed['days'][-1]['hungry'],0)
        self.assertGreater(fixed['days'][-1]['missed'],0)
        self.assertEqual(scaled['days'][-1]['missed'],0)
        self.assertEqual((fixed['fund'],scaled['fund']),(960000,1200000))
