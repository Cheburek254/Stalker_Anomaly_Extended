from pathlib import Path
import os
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import industry_lab as sim

class Industry(unittest.TestCase):
    def setUp(self):
        self.vm=sim.engine()
        self.lua=self.vm.execute
        self.lua("""
            h,i,b=lz_factions,lz_industry,lz_imports
            side="csky"
            s=h.new(lz_supply.new(0))
            f=h.add_team(s,side,"base",0)
            r=h.add_team(s,"renegade","haven",0)
            h.hostile(s,side,r.id,true)
            assert(h.add_post(s,"jetty","perimeter",side,7,2,{csky=true,renegade=true}))
            p=s.posts.jetty
            d=i.enable(s,40000,5000,12)
            c=i.plant(s,side,"jetty")
            c.auto=false
            u=d.player
            cash=f.cash
            function step(t) assert(h.advance(s,t)) end
            function act(op,arg,n) return i.command(s,d.next_id,side,op,arg,n) end
            function close()
                p.owner,p.controlled_until=r.id,100
            end
        """)

    def test_scarce_gather_and_delayed_work(self):
        self.lua("""
            a=i.site(s,p.id,"raw",2,3,2)
            f.ammo=2
            assert(not act("gather","base") and act("gather",p.id))
            assert(p.stock==0 and a.held==2 and u.raw==0 and not act("make","ammo"))
            step(6)
            assert(u.raw==2 and not i.command(s,1,side,"gather",p.id))
            assert(not act("make","meds") and act("make","ammo"))
            assert(u.raw==0 and u.cash==4700 and s.workshop==300)
            step(12)
            assert(u.ammo==0 and c.job and not act("sell","ammo",2))
            step(18)
            assert(u.ammo==2 and not act("sell","ammo",3) and act("sell","ammo",2))
            assert(f.ammo==4 and f.cash==cash-1800 and u.ammo==0 and u.cash==6500)
            step(48)
            assert(c.batches==1 and p.stock==2 and a.left==1 and act("gather",p.id))
            step(120)
            assert(a.left==0 and p.stock==1 and u.raw==2 and a.extracted==3)
        """)

    def test_disputed_site_and_corridor(self):
        self.lua("""
            a=i.site(s,p.id,"herbs",2,4,1)
            assert(act("gather",p.id))
            close()
            step(6)
            assert(u.herbs==0 and not u.busy and p.stock==2 and not act("gather",p.id))
            assert(h.broker(s,side,r.id,"corridor",18,p.id))
            assert(act("gather",p.id))
            step(12)
            assert(u.herbs==2 and not act("make","food") and act("make","meds"))
            step(24)
            assert(u.meds==1 and p.stock==1 and not u.busy)
        """)

    def test_shop_updates_supply_and_invalidates_old_price(self):
        self.lua("""
            m=lz_supply
            m.add_shop(s.market,"depot","k00_marsh",5000)
            m.add_item(s.market,"depot","bread",{target=2,base=800,ask=1,bid=.5},1)
            h.supplier(s,side,"depot","bread","food")
            u.raw=2
            assert(act("make","food"))
            step(6)
            before=m.quote(s.market,"depot","bread","buy")
            assert(act("shop","food") and not act("shop","food"))
            assert(u.food==1 and u.cash>4700 and u.cash+s.market.shops.depot.cash==9700)
            assert(not m.trade(s.market,before,10000,0))
        """)

    def test_direct_sale_and_protected_cash(self):
        self.lua("""
            f.raw,u.raw=2,2
            f.cash=f.reserve+799
            assert(not act("sell","raw",2) and u.raw==2)
            f.cash=f.cash+1
            assert(act("sell","raw",2) and f.cash==f.reserve and u.cash==5800)
            assert(not act("courier","shadow"))
        """)

    def test_npc_carries_herbs_and_cannot_double_take(self):
        self.lua("""
            a=i.site(s,p.id,"herbs",2,0,0)
            q=h.add_squad(s,"patrol",side,9)
            step(6)
            assert(act("gather",p.id))
            step(12)
            assert(not q.herbs and u.herbs==2)
            p.stock=2
            step(24)
            assert(q.herbs==2 and p.stock==0 and not f.herbs)
            step(48)
            assert(f.herbs==2 and not q.herbs)
        """)

    def test_hq_slot_and_retail_fallback(self):
        self.lua("""
            c.auto=true
            f.ammo,u.raw=1,2
            step(6)
            assert(c.job and f.raw==16 and f.ammo==1 and not act("make","food"))
            step(12)
            assert(f.raw==16 and f.ammo==1 and f.craft==300)
            step(18)
            assert(f.ammo==3 and c.batches==1 and f.raw==14)
            step(30)
            assert(f.ammo==5 and c.batches==2 and s.workshop==600)
            f.ammo,f.raw,d.foreign=0,0,0
            lz_supply.add_shop(s.market,"shop","k00_marsh",5000)
            lz_supply.add_item(s.market,"shop","ammo_9x18_fmj",{target=2,base=800,ask=1,bid=.5},1)
            h.supplier(s,side,"shop","ammo_9x18_fmj","ammo")
            step(36)
            assert(f.ammo==1 and not c.ship and not c.job)
        """)

    def test_legal_payment_wait_and_return(self):
        self.lua("""
            assert(not act("invest","official") and act("courier","official"))
            assert(c.ship.escrow==3120 and d.foreign==6 and not act("courier","shadow"))
            close()
            step(24)
            assert(c.ship.waiting and u.busy and u.cash==5000)
            step(48)
            assert(not c.ship and c.last.outcome=="returned" and not u.busy)
            assert(d.foreign==12 and f.cash==cash and u.cash==5000 and not act("courier","official"))
            step(60)
            assert(h.broker(s,side,r.id,"corridor",36,p.id))
            assert(act("courier","official"))
            d.link=false
            step(84)
            assert(u.cash==5600 and c.kits==6 and d.sellers==2520 and f.cash==cash-3120)
            assert(not b.resolve(s,side) and not act("courier","official"))
        """)

    def test_shadow_success_and_no_reroll(self):
        self.lua("""
            d.link=false
            assert(not act("courier","official") and act("invest","shadow"))
            assert(u.cash==2000 and f.cash==cash-5300 and d.foreign==8)
            d.seed=1
            step(11)
            assert(u.cash==2000 and u.busy)
            step(12)
            step(12)
            assert(u.cash==7300 and not u.busy and c.kits==4 and d.sellers==3000)
            assert(not h.advance(s,11))
        """)

    def test_lost_stake_and_unpaid_courier(self):
        self.lua("""
            d.seed=1
            assert(act("invest","shadow"))
            step(12)
            assert(c.lost==4 and c.kits==0 and u.cash==2000 and f.cash==cash)
            step(24)
            d.seed=1
            assert(not act("invest","shadow") and act("courier","shadow"))
            step(36)
            assert(c.lost==8 and d.sellers==6000 and f.cash==cash-3000 and u.cash==2000)
            step(48)
            d.seed=40000
            assert(act("courier","shadow"))
            step(60)
            assert(u.cash==3100 and c.received==4 and f.cash==cash-7100 and d.foreign==0)
            assert(not b.order(s,r.id,"shadow","hq"))
        """)

    def test_shared_import_inventory_and_access(self):
        self.lua("""
            z=i.plant(s,r.id)
            assert(z.contact and not z.permit and not b.order(s,r.id,"official","hq"))
            d.foreign=6
            assert(b.order(s,side,"official","hq"))
            assert(not b.order(s,r.id,"shadow","hq"))
            step(24)
            assert(d.foreign==0 and c.kits==6 and not b.order(s,r.id,"shadow","hq"))
            c.auto=true
            f.raw,f.ammo=0,0
            step(42)
            assert(c.used==2 and f.ammo==2 and c.kits==4)
        """)

    def test_all_depots_and_long_time_jump(self):
        self.lua("""
            for _,tag in ipairs({"army","ecolog","dolg","stalker","freedom","bandit",
                                 "killer","isg","greh","monolith"}) do
                h.add_team(s,tag,tag.."_base",0)
            end
            function rollout(partial)
                for tag,team in pairs(s.teams) do
                    if not d.plants[tag] then i.plant(s,tag) end
                    team.ammo,team.raw=0,0
                end
                d.foreign=90
                d.link=false
                c.auto=true
                if partial then for t=1,72 do step(t) end else step(72) end
                local sum=0
                for tag,line in pairs(d.plants) do
                    if not line.contact then assert(line.ordered==0)
                    else assert(line.ordered>0) end
                    assert(line.received==line.kits+line.used)
                    sum=sum+line.ordered
                end
                assert(sum+d.foreign==90)
            end
            function clone(tab)
                local out={}
                for k,v in pairs(tab) do out[k]=type(v)=="table" and clone(v) or v end
                return out
            end
            local old=clone(s)
            rollout(false)
            local first=s
            s,d,c=old,old.industry,old.industry.plants[side]
            rollout(true)
            for tag,line in pairs(d.plants) do
                local ref=first.industry.plants[tag]
                assert(line.lost==ref.lost and line.used==ref.used and line.ordered==ref.ordered)
                assert(first.teams[tag].cash==s.teams[tag].cash)
            end
        """)

    @unittest.skipUnless(os.getenv('LZ_GAME'),'needs local Anomaly data')
    def test_six_weeks(self):
        game=Path(os.environ['LZ_GAME'])
        facts,world=sim.lab.catalog(game),sim.lab.read_world(game)
        def run(mode,**kwargs):
            return sim.run(self.vm,facts,world,mode,**kwargs)
        rows=[run(mode) for mode in sim.MODES]
        base,local,legal,shadow,mixed=rows
        self.assertTrue(all(r['missed']==0 for r in rows))
        self.assertGreater(local['guarded'],base['guarded'])
        self.assertLess(mixed['empty'],local['empty'])
        self.assertGreater(legal['received'],0)
        self.assertGreater(shadow['received'],0)
        self.assertEqual(run('mixed',scarce=False)['spent'],0)
        self.assertGreater(run('shadow',seed=1)['lost'],0)
