import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import campaign as sim


class Campaign(unittest.TestCase):
    def setUp(self):
        self.vm=sim.engine()
        self.vm.execute("""
            local world=lz_factions.new(lz_supply.new(0))
            lz_industry.enable(world,153,10000,0)
            lz_enterprise.enable(world,0,{})
            c=lz_campaign.new(world,"stalker")
            u=world.industry.player
            apply=lz_campaign.apply
            function send(k,...)return apply(c,c.seq,k,...) end
        """)

    def test_only_one_settlement_per_task_even_after_clock_changes(self):
        self.vm.execute("""
            assert(send("accept",1,5000))
            assert(not send("accept",2,6000))
            local seq=c.seq
            assert(not send("finish",2) and send("finish",1)==5000)
            assert(not apply(c,seq,"finish",1) and not send("finish",1))
            assert(not send("accept",1,5000))
            assert(send("accept",2,6000) and send("finish",2))
            assert(c.credit.family.dues[1].at==168)
            assert(send("advance",24,false) and send("advance",72,true))
            assert(c.credit.clock==24 and c.credit.now==72)
            assert(not send("advance",72,true) and not send("advance",48,true))
            assert(send("advance",216,true) and lz_credit.arrears(c.credit,"family")==80000)
            assert(not send("pay","family",21001))
            local n=c.seq
            assert(send("pay","family",20000)==-20000)
            assert(not apply(c,n,"pay","family",1000))
            assert(u.cash==1000 and c.credit.jobs==2 and c.credit.family.paid==20000)
        """)

    def test_cargo_advance_is_not_bank_income(self):
        self.vm.execute("""
            local q={item="box",currency="RUB",hour=0,mode="advance",insured=true,here=1000,
                there=1600,eta=48,squad="courier",buyer="dealer"}
            assert(send("consign",q)==520 and c.sales==0)
            assert(not send("consign",q) and not send("key",1))
            assert(send("advance",48,true) and send("resolve",1,1,"lost"))
            assert(not send("resolve",1,2,"claim"))
            assert(send("advance",72,true))
            assert(send("resolve",1,2,"claim")==400 and not send("resolve",1,2,"claim"))
            assert(c.sales==0 and u.cash==10920 and c.credit.weeks[0]==-160)
            assert(not send("expense",10921) and not send("expense",-1))
        """)

    def test_atomic_purchase_and_finite_stock(self):
        self.vm.execute("""
            local m=c.world.market
            lz_supply.add_shop(m,"vendor","unknown",0)
            lz_supply.add_item(m,"vendor","water",{base=175,target=1,ask=1,bid=.2},1)
            assert(send("stock","vendor","water")==-175)
            assert(not send("stock","vendor","water") and u.water==1)
            assert(m.shops.vendor.cash+u.cash==10000 and c.expenses==175)
        """)

    def test_timing_and_reference_loot(self):
        rows=sim.schedule([6000],3.5,153)
        self.assertEqual([sum(r[k] for r in rows) for k in ('n','people','mutants','artifacts')],
                         [147,126,168,15])
        self.assertEqual(sum(r['n'] for r in sim.schedule([6000],3.5,153,True)),126)
        self.assertEqual(rows,sim.schedule([6000],3.5,153))

    def test_payback_requires_stable_gain(self):
        home=[dict(funds=100) for _ in range(5)]
        line=[dict(funds=v,line=200) for v in (90,110,95,101,103)]
        self.assertEqual(sim.payback(home,line),4)
        line[-1]['funds']=80
        self.assertEqual(sim.payback(home,line),0)


@unittest.skipUnless(os.getenv('LZ_GAME'),'needs extracted 1.5.3')
class Integrated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=sim.inputs(Path(os.environ['LZ_GAME']))

    def test_new_runtime_mid_task_with_delivery_loan_cargo_and_home(self):
        params=sim.VARIANTS['full']
        a=sim.run(self.data,**params)
        b=sim.run(self.data,checkpoint=True,**params)
        self.assertEqual(a,b)
        r,h=a
        self.assertTrue(r['installed_part'] and r['production'] and r['imported'] and r['batches'])
        self.assertGreater(r['borrowed'],0)
        self.assertEqual(r['returned']*100,r['borrowed']*108)
        self.assertGreater(r['refunds'],0)
        self.assertEqual([h[i-1]['paid'] for i in [7,21,42]],[80000,240000,480000])
        self.assertEqual(r['short'],0)

    def test_cross_checkpoint_details(self):
        vm=sim.engine()
        sim.start(self.data,vm,sim.settings(self.data,**sim.VARIANTS['full']))
        g=vm.globals()
        for d in range(1,21):
            g.begin_day(d)
            g.finish_day()
        g.begin_day(21)
        vm=sim.resume(vm)
        vm.execute("""
            assert(run.task.id==run.credit.jobs+1 and run.credit.loan and lz_core.delivery())
            assert(run.cargo.contracts[20].status=="enroute")
            assert(lz_home.get(1).owned and lz_home.get(1).report.total==0)
            assert(run.world.industry.enterprise.keys[lz_home.sites[1].id])
            assert(not lz_campaign.apply(run,run.seq,"key",1))
            assert(run.world.hour==480 and run.credit.now==480)
            finish_day()
            assert(run.parts.lz_ak_cover.active and not run.kit and not lz_core.delivery())
        """)

    def test_all_origins_at_their_reference_pace(self):
        vm=sim.engine()
        for k,r in sim.ORIGINS.items():
            with self.subTest(origin=k):
                x,h=sim.run(self.data,vm,origin=k,pace=r['pace'])
                self.assertEqual(x['owed'],0)
                self.assertEqual(x['short'],0)
                self.assertEqual(h[41]['jobs'],42*r['pace'])
                self.assertTrue(all(d['funds']>=0 and d['stock']>=0 for d in h))

    def test_pace_stress_and_base_comparisons(self):
        vm=sim.engine()
        def case(**opts):
            return sim.run(self.data,vm,**opts)[0]
        low,main,high=[case(pace=p) for p in (2,3.5,6)]
        self.assertTrue(low['owed'] and low['alerts'] and low['hunts'])
        self.assertTrue(60<=main['share']<=70 and not main['owed'])
        self.assertGreater(high['funds'],main['funds'])
        self.assertEqual(case(proof=True)['funds']-main['funds'],120000)
        room,upgrade,slow=[case(**sim.VARIANTS[v]) for v in ('room','upgrade','slow')]
        self.assertTrue(upgrade['funds']>room['funds']>slow['funds'])
        self.assertEqual(case(gear=False,house=3,pace=6)['batches'],0)
        self.assertEqual(case(rest=True)['jobs'],126)
