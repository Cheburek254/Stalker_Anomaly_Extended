from pathlib import Path
import os
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import enterprise_lab as lab

class Enterprise(unittest.TestCase):
    def setUp(self):
        self.vm=lab.engine()
        self.lua=self.vm.execute
        self.lua("""
            h,i,x,b=lz_factions,lz_industry,lz_enterprise,lz_bazaar
            s=h.new(lz_supply.new(0))
            tag="csky"
            pump="mar_smart_terrain_5_8"
            mill="jup_b200"
            gas="val_smart_terrain_9_4"
            home="mar_smart_terrain_4_5"
            f=h.add_team(s,tag,"camp",0)
            r=h.add_team(s,"renegade","haven",0)
            h.hostile(s,tag,r.id,true)
            assert(h.add_post(s,"jetty","perimeter",tag,7,0,{csky=true,renegade=true}))
            p=s.posts.jetty
            d=i.enable(s,40000,40000,40)
            c=i.plant(s,tag,p.id)
            c.auto=false
            z=i.plant(s,r.id)
            z.auto=false
            u=d.player
            e=x.enable(s,18000,{parts=5,filter=2,binder=3})
            m=e.market
            function step(t) assert(h.advance(s,t)) end
            function act(op,arg,side) return i.command(s,d.next_id,side or tag,op,arg) end
            function block() p.owner,p.controlled_until=r.id,999 end
            function build()
                assert(x.key(s,home,true))
                u.parts,u.binder,u.raw,u.herbs=6,2,20,4
                assert(act("install",home))
                w=e.home
            end
        """)

    def test_one_shelter_and_prepaid_line(self):
        self.lua("""
            assert(not act("install",home) and not x.key(s,"camp",true))
            assert(not x.key(s,"jetty",true) and not x.key(s,"unknown",true))
            build()
            assert(u.cash==28000 and u.parts==4 and not act("install",home))
            assert(not act("batch","cash") and act("batch","ammo"))
            assert(not act("batch","food") and not act("upgrade") and not u.busy)
            assert(not i.command(s,2,tag,"batch","ammo"))
            assert(act("courier","official"))
            step(12)
            assert(w.box.ammo==2 and u.ammo==0 and u.busy and not act("collect","ammo"))
            step(24)
            assert(x.key(s,home,false) and not act("collect","ammo"))
            assert(x.key(s,home,true) and act("collect","ammo"))
            assert(u.ammo==2 and not act("collect","ammo") and s.workshop==12100)
        """)

    def test_upgrade_maintenance_and_single_output(self):
        self.lua("""
            build()
            assert(act("upgrade") and not act("upgrade") and u.binder==0)
            assert(not act("maintain"))
            for k=1,6 do assert(act("batch","ammo"));step(k*6) end
            assert(w.batches==6 and w.box.ammo==18 and u.raw==8)
            assert(not act("batch","ammo") and act("maintain") and w.wear==0)
            assert(s.workshop==21400 and u.cash==18600 and u.parts==2)
            assert(act("batch","meds"))
            step(42)
            assert(u.herbs==2 and w.box.meds==2 and not act("maintain"))
        """)

    def test_partial_contract_and_shared_demand(self):
        self.lua("""
            build()
            assert(act("upgrade") and not act("contract","ammo"))
            f.ammo=3
            f.cash=f.reserve+899
            assert(not act("contract","ammo") and u.raw==20)
            f.cash=f.reserve+900
            assert(act("contract","ammo") and w.job.escrow==900)
            assert(f.cash==f.reserve and not act("contract","ammo"))
            c.auto=true
            f.cash=f.cash+5000
            assert(not i.plan(s,f) and not c.job)
            step(6)
            assert(f.ammo==4 and w.box.ammo==2 and w.paid==900 and u.cash==20300)
            step(18)
            assert(f.ammo==4 and w.batches==1 and u.cash==20300)
        """)

    def test_blockade_refund_and_corridor(self):
        self.lua("""
            build()
            local initial=f.cash
            f.ammo=0
            assert(act("contract","ammo"))
            block()
            step(30)
            assert(w.job and f.cash==initial-1800 and w.box.ammo==0)
            step(36)
            assert(not w.job and f.cash==initial and w.box.ammo==2 and w.returned==1)
            assert(not act("contract","ammo") and w.paid==0)
            assert(h.broker(s,tag,r.id,"corridor",24,p.id))
            assert(act("contract","ammo"))
            step(48)
            assert(w.paid==1800 and w.box.ammo==2 and f.ammo==2)
        """)

    def test_dealer_prices_and_stale_quotes(self):
        self.lua("""
            assert(not b.quote(s,"parts","buy"))
            assert(act("join") and not act("join") and u.cash==38800)
            local total=u.cash+m.cash
            local q=b.quote(s,"parts","buy")
            assert(act("deal",q) and not act("deal",q))
            local q2=b.quote(s,"parts","buy")
            assert(q2.delta<q.delta and u.parts==1)
            local sell=b.quote(s,"parts","sell")
            assert(sell.delta < -q.delta and act("deal",sell))
            assert(u.parts==0 and u.cash<38800 and m.stock.parts==5)
            assert(not act("deal",b.quote(s,"parts","sell")))
            q=b.quote(s,"parts","buy")
            q.delta=0
            assert(not act("deal",q))
            assert(not b.quote(s,"cash","buy") and not b.quote(s,"fuel","buy"))
            assert(act("deal",b.quote(s,"parts","buy")))
            assert(act("deal",b.quote(s,"parts","buy")))
            assert(not b.quote(s,"parts","buy") and not b.supply(s,f,"filter","buy"))
            step(24)
            assert(b.quote(s,"parts","buy") and u.cash+m.cash==total)
        """)

    def test_contact_and_finite_till(self):
        self.lua("""
            c.contact=false
            assert(not act("join"))
            c.contact=true
            assert(act("courier","shadow"))
            step(12)
            local before=u.cash
            assert(act("join") and u.cash==before)
            m.cash=0
            assert(not b.quote(s,"parts","sell"))
            u.cash=0
            assert(not act("deal",b.quote(s,"filter","buy")) and m.stock.filter==2)
        """)

    def test_npc_consumes_stock_and_invalidates_player_quote(self):
        self.lua("""
            assert(act("join"))
            local old=b.quote(s,"filter","buy")
            f.herbs,f.meds,c.auto=2,2,true
            step(6)
            assert(c.job.special and c.job.eta==12 and m.stock.filter==1)
            assert(not act("deal",old) and f.filter==0)
            step(12)
            assert(e.special[tag]==1 and f.meds==4 and f.herbs==0)
            f.meds,f.herbs,c.contact=3,2,false
            step(18)
            assert(not c.job.special and c.job.eta==30)
            step(30)
            assert(f.meds==4 and e.special[tag]==1 and m.stock.filter==1)
        """)

    def test_emergency_buyer_uses_consigned_goods(self):
        self.lua("""
            f.ammo,f.raw,d.foreign,c.auto=0,0,0,true
            u.ammo=1
            assert(act("join") and act("deal",b.quote(s,"ammo","sell")))
            assert(m.stock.ammo==1 and u.ammo==0)
            local total=f.cash+m.cash
            step(6)
            assert(m.stock.ammo==0 and f.ammo==1 and total==f.cash+m.cash)
        """)

    def test_all_twelve_profiles_complete_using_one_component(self):
        self.lua("""
            local tags={"army","isg","ecolog","killer","monolith","dolg","freedom",
                        "greh","bandit","stalker","csky","renegade"}
            for _,side in ipairs(tags) do
                local team=s.teams[side] or h.add_team(s,side,side.."_base",0)
                local line=d.plants[side] or i.plant(s,side)
                line.auto=true
                local pr=x.profile(side)
                assert(pr.kind==team.specialty)
                team.herbs,team[pr.kind],team[pr.item]=2,0,1
                if pr.kind=="food" then h.add_squad(s,"unit_"..side,side,1).online=true end
            end
            step(6)
            for _,side in ipairs(tags) do
                local pr=x.profile(side)
                local j=d.plants[side].job
                assert(j.special and j.n==(pr.kind=="meds" and 1 or 2)+pr.bonus)
                assert(s.teams[side][pr.item]==0 and j.eta==6+pr.hours)
                d.plants[side].auto=false
            end
            step(18)
            for _,side in ipairs(tags) do
                local pr=x.profile(side)
                local out=d.plants[side].output
                assert(e.special[side]==1 and s.teams[side][pr.kind]==out[pr.kind])
                if pr.extra then assert(out[pr.extra]==1) end
            end
        """)

    def test_station_quest_guard_route_and_maintenance(self):
        self.lua("""
            local a=x.register(s,pump,7,p.id)
            step(24)
            assert(a.made==0 and not act("direct",pump))
            a.reserved=false
            block()
            step(48)
            assert(a.made==0)
            p.owner=tag
            step(168)
            assert(a.made==5 and a.wear==5 and a.stock==2)
            u.raw=1
            local start=f.cash
            assert(act("service",pump) and not act("service",pump))
            assert(f.cash==start-900 and u.cash==40900 and u.raw==0)
            assert(act("direct",pump) and u.filter==1 and u.cash==40420)
            step(288)
            assert(a.stock==0 and a.made==7 and a.repairs==1)
        """)

    def test_contested_post_changes_operator(self):
        self.lua("""
            for _,id in ipairs({home,pump,mill}) do
                assert(not h.add_post(s,id,"perimeter",tag,7,0,{csky=true}))
            end
            assert(h.add_post(s,gas,"perimeter",tag,7,0,{csky=true,renegade=true}))
            local a=x.register(s,gas,5)
            local army=h.add_team(s,"army","fort",0)
            assert(x.priority(s,army,gas)==4)
            army.fuel=3
            assert(x.priority(s,army,gas)==0)
            assert(not pcall(i.site,s,gas,"raw",3,9,1))
            step(24)
            assert(a.made==0)
            local q=h.add_squad(s,"watch",tag,9)
            local v=s.posts[gas]
            v.guard,q.post,q.action=q.id,gas,"guard"
            step(48)
            assert(a.made==1 and f.fuel==1)
            q.online=true
            step(72)
            assert(a.made==1)
            local y=h.add_squad(s,"other",r.id,5)
            v.guard,v.owner,y.post,y.action=y.id,r.id,gas,"guard"
            step(96)
            assert(a.made==2 and r.fuel==1 and f.fuel==1)
        """)

    def test_special_order_is_limited_and_respects_reserve(self):
        self.lua("""
            u.filter=2
            f.cash=f.reserve+647
            assert(not act("deliver","filter"))
            f.cash=f.cash+1
            assert(act("deliver","filter") and not act("deliver","filter"))
            assert(f.cash==f.reserve and u.filter==1 and f.filter==1 and u.cash==40648)
        """)

    @unittest.skipUnless(os.getenv('LZ_GAME'),'needs local Anomaly data')
    def test_six_weeks(self):
        inputs=lab.data(Path(os.environ['LZ_GAME']))
        rows=[lab.run(self.vm,inputs,mode) for mode in ('idle','basic','resell','upgraded')]
        idle,basic,resell,upgraded=rows
        self.assertTrue(all(v['made']>0 for v in idle['sites'].values()))
        self.assertTrue(all(row['special']>0 for row in rows))
        self.assertGreater(resell['cash'],basic['cash'])
        self.assertGreater(upgraded['leftover'],0)
        self.assertEqual(resell['paid'],basic['paid'])
        self.assertEqual(resell,lab.run(self.vm,inputs,'resell'))
