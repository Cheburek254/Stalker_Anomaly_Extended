from pathlib import Path
import os
import sys
import unittest

from test_credit import model
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import economy
import scenarios

GAME=os.getenv("LZ_GAME")

class Supply(unittest.TestCase):
    def setUp(self):
        self.lua=scenarios.engine()
        self.run_lua=self.lua.execute
        self.run_lua("""
            a=lz_supply
            w=a.new(3500)
            a.add_shop(w,"base","l01_escape",5000)
            a.add_shop(w,"post","l01_escape",10000)
            p={base=1000,target=10,ask=1.2,bid=0.2}
            a.add_item(w,"base","bandage",p,10)
            a.add_item(w,"post","bandage",p,2)
            src=w.shops.base; dst=w.shops.post
            f=src.goods.bandage; g=dst.goods.bandage
            function ask() return a.prices(w,"post","bandage") end
        """)

    def test_hysteresis_and_replay(self):
        self.run_lua("""
            assert(ask()==1680 and g.alert=="urgent" and g.need==8)
            local q=a.quote(w,"post","bandage","sell")
            assert(not a.trade(w,q,0,0))
            assert(a.trade(w,q,0,1)==280 and not a.trade(w,q,0,1))
            assert(g.stock==3 and g.alert=="order")
            for n=4,9 do
                local quote=a.quote(w,"post","bandage","sell")
                assert(a.trade(w,quote,0,1))
                assert(g.alert==(n==9 and "normal" or "order"))
            end
            for n=8,6,-1 do
                local quote=a.quote(w,"post","bandage","buy")
                assert(not a.trade(w,quote,0,0))
                assert(a.trade(w,quote,5000,0))
                assert(g.alert==(n==6 and "order" or "normal"))
            end
            local stale=a.quote(w,"post","bandage","buy")
            a.advance(w,1)
            assert(not a.trade(w,stale,5000,0))
        """)

    def test_route_conservation_and_closure(self):
        self.run_lua("""
            local id=a.reserve(w,"base","post","bandage",8,4000)
            assert(id and not a.reserve(w,"base","post","bandage",1,100))
            assert(f.reserved==8 and f.stock==10 and g.incoming==8 and g.need==0)
            assert(dst.cash+src.cash+w.routes[id].escrow==15000)
            assert(not a.route(w,id,"arrive"))
            assert(a.route(w,id,"dispatch") and not a.route(w,id,"dispatch"))
            assert(a.route(w,id,"delay") and ask()==1680)
            assert(f.stock==2 and f.reserved==0 and g.stock==2)
            assert(a.route(w,id,"arrive") and not a.route(w,id,"arrive"))
            assert(ask()==1200 and g.alert=="normal")
            assert(f.stock+g.stock==12 and dst.cash+src.cash==15000 and src.cash==9000)
        """)

    def test_cancel_loss_and_return(self):
        self.run_lua("""
            for _,outcome in ipairs({"cancel","return","lost"}) do
                local id=a.reserve(w,"base","post","bandage",6,7800)
                if outcome~="cancel" then assert(a.route(w,id,"dispatch")) end
                assert(a.route(w,id,outcome) and not a.route(w,id,"arrive"))
                assert(dst.cash==10000 and src.cash==5000 and g.stock==2)
                assert(f.reserved==0 and g.incoming==0 and g.need==8)
                assert(f.stock==(outcome=="lost" and 4 or 10))
            end
        """)

    def test_no_instant_profit_on_last_unit(self):
        self.run_lua("""
            a.add_item(w,"post","rare",{base=1250,target=1,ask=0.8,bid=4},1)
            local buy=a.quote(w,"post","rare","buy")
            local paid=a.trade(w,buy,2000,0)
            assert(paid<0 and not a.quote(w,"post","rare","buy"))
            local sell=a.quote(w,"post","rare","sell")
            local back=a.trade(w,sell,0,1)
            assert(back>0 and back+paid<0)
        """)

    def test_time_and_budget(self):
        self.run_lua("""
            function simulate(step)
                local s=a.new(0)
                a.add_shop(s,"b","l01_escape",0)
                a.add_item(s,"b","bandage",p,10)
                assert(a.demand(s,"b","bandage",2,20000))
                for i=step,168,step do assert(a.advance(s,i)) end
                local h=s.shops.b
                assert(not a.advance(s,167))
                assert(h.cash+h.demand.bandage.budget==20000)
                assert(h.demand.bandage.consumed==10 and h.goods.bandage.stock==0)
                assert(h.goods.bandage.pressure==25)
                return h.cash
            end
            assert(simulate(1)==simulate(168))
            assert(a.demand(w,"post","bandage",1,10))
            assert(a.advance(w,12) and g.stock==2 and g.pressure==0)
        """)

    def test_reservations_crafting_and_repair(self):
        self.run_lua("""
            a.add_item(w,"base","tape",p,1)
            a.add_item(w,"base","kit",p,0)
            a.reserve(w,"base","post","bandage",8,1500)
            assert(not a.process(w,"base",{tape=1,bandage=3},"kit",1,100,100))
            assert(f.stock==10 and src.goods.tape.stock==1)
            assert(a.process(w,"base",{tape=1,bandage=2},"kit",1,100,100)==-100)
            assert(f.stock==8 and src.goods.tape.stock==0)
            assert(a.process(w,"base",{kit=1},nil,nil,500,500)==-500)
            assert(src.goods.kit.stock==0 and src.cash==5600)
        """)

    def test_supplier_choice_road_block_and_risk(self):
        self.run_lua("""
            a.add_shop(w,"far","l01_escape",2500)
            a.add_item(w,"far","bandage",p,12)
            local roads={{source="base",open=false,risk=0,freight=5},
                         {source="far",open=true,risk=25,freight=90}}
            local best=a.plan(w,"post","bandage",roads)
            -- 12 units for a target of 10: 1080 retail, 648 wholesale, 810 with risk.
            assert(best.source=="far" and best.unit==900 and best.n==6)
            roads[1].open=true
            best=a.plan(w,"post","bandage",roads)
            assert(best.source=="base" and best.unit==725 and best.n==4)
            assert(a.reserve(w,best.source,best.dest,best.item,best.n,best.invoice))
            assert(a.plan(w,"post","bandage",roads).source=="far")
            roads[2].open=false
            assert(not a.plan(w,"post","bandage",roads))
        """)

    def test_crisis(self):
        self.run_lua("""
            a.add_shop(w,"broke","l01_escape",0)
            a.advance(w,5)
            assert(a.crisis(w,"broke",10000) and not a.crisis(w,"broke",300))
            assert(a.available(w,"broke","emergency") and a.available(w,"broke","debt"))
            a.advance(w,52)
            assert(not a.available(w,"broke","trade") and w.rescue==0)
            a.advance(w,53)
            assert(a.available(w,"broke","trade") and w.shops.broke.cash==3500)
            a.advance(w,72)
            assert(w.shops.broke.cash==3500)
        """)

@unittest.skipUnless(GAME,"Set LZ_GAME to local unpacked 1.5.3 data")
class ActualData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts=economy.catalog(Path(GAME))
        cls.vm=scenarios.engine()
        cls.rows=scenarios.starts(cls.vm,cls.facts)

    def test_all_stock(self):
        s=scenarios.populate(self.vm,self.facts)
        self.vm.globals().world=s
        self.vm.execute("""
            local count,shops=0,0
            local a=lz_supply
            for id,h in pairs(world.shops) do
                shops=shops+1
                assert(next(h.goods)~=nil)
                for item,g in pairs(h.goods) do
                    count=count+1
                    local ask,bid=a.prices(world,id,item)
                    assert(ask>bid and bid>=0 and g.stock==g.target)
                    local q=a.quote(world,id,item,"buy")
                    local amount=a.trade(world,q,2147483647,0)
                    assert(amount==-ask and g.stock==g.target-1)
                    local resale=a.quote(world,id,item,"sell")
                    if resale then
                        assert(resale.delta<ask)
                        assert(a.trade(world,resale,0,1)==resale.delta)
                        assert(g.stock==g.target)
                    end
                end
            end
            assert(shops==66 and count==4641)
        """)

    def test_reference_prices_and_independent_traders(self):
        s=scenarios.populate(self.vm,self.facts)
        a=self.vm.globals().lz_supply
        name="esc_2_12_stalker_trader"
        self.assertEqual(a.prices(s,name,"bandage"),(1200,200))
        self.assertEqual(s.shops[name].goods.bandage.target,4)
        self.assertEqual(s.shops[name].goods.ammo_9x18_fmj.target,8)
        merchants=[t['id'] for t in self.facts['traders'] if t['profile']=='trade_generic_medic']
        self.assertGreater(len(merchants),2)
        q=a.quote(s,merchants[0],"bandage","buy")
        self.assertTrue(a.trade(s,q,10000,0))
        for merchant in merchants[1:]:
            self.assertEqual(s.shops[merchant].goods.bandage.stock,3)

    def test_six_weeks_all_shops_conserve_stock_and_cash(self):
        s=scenarios.populate(self.vm,self.facts)
        self.vm.globals().world=s
        self.vm.execute("""
            local a=lz_supply
            local cash,qty=0,0
            for id,h in pairs(world.shops) do
                cash=cash+h.cash
                for item,g in pairs(h.goods) do
                    assert(a.demand(world,id,item,1,8000))
                    cash=cash+8000
                    qty=qty+g.stock
                end
            end
            assert(a.advance(world,42*24))
            for id,h in pairs(world.shops) do
                cash=cash-h.cash
                for item,g in pairs(h.goods) do
                    local d=h.demand[item]
                    assert(g.stock>=0 and d.budget>=0 and g.pressure<=25)
                    qty=qty-g.stock-d.consumed
                    cash=cash-d.budget
                end
            end
            assert(qty==0 and cash==0)
        """)

    def test_faction_registry_and_budget(self):
        script=scenarios.SCRIPTS/'lz_debtor.script'
        self.assertEqual(script.read_bytes().replace(b'\\r\\n',b'\\n'),scenarios.render_lua(self.rows))
        starts=economy.parse(Path(GAME)/'configs/plugins/new_game_start_locations.ltx')
        self.assertEqual({r['id']+'_start_locations' for r in self.rows},
                         {k for k in starts if k.endswith('_start_locations') and not k.startswith('zombied')})
        self.assertEqual(len(self.rows),12)
        for t in self.rows:
            self.assertTrue(60<=t['share']<=70,t)
            self.assertIn(t['area'],[v.split(',')[0] for k,v in starts[t['id']+'_start_locations'].items() if k!='_parents'])
        self.assertEqual(self.rows[0]['amount'],480000)

    def test_faction_contracts(self):
        vm=model('lz_debtor','lz_credit','lz_collectors')
        vm.execute("""
            function exercise(id,amount,code)
                local b=lz_credit.new_for(id)
                local function step(op,...) return lz_credit.apply(b,b.next_id,op,...) end
                assert(b.family.origin==id and b.family.tender==code)
                assert(not step("demand") and step("record","job",8000))
                assert(not step("demand") and step("record","job",4000))
                assert(step("time",96,true) and step("demand"))
                for i,week in ipairs({1,3,6}) do
                    assert(step("time",96+168*week,true))
                    assert(lz_credit.arrears(b,"family")==amount*week/6)
                end
                assert(step("pay","family",amount,amount))
                assert(not step("proof","other"))
                local proof=id=="stalker" and "driver" or "proof_"..id
                assert(step("proof",proof)==amount/4 and not step("proof",proof))
                assert(not lz_collectors.order(b,false))
            end
            assert(not lz_credit.new_for("zombied"))
        """)
        for t in self.rows:
            vm.globals().exercise(t['id'],t['amount'],t['currency'])
