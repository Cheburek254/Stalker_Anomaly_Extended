import os
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import campaign as sim


class Skills(unittest.TestCase):
    def setUp(self):
        self.vm=sim.engine()
        self.lua=self.vm.execute
        self.lua("sk=lz_skills; c=lz_core")

    def test_curves_and_caps(self):
        self.lua("""
            assert(sk.level(0)==0 and sk.level(10)==0 and sk.level(11)==1)
            assert(sk.level(599)==19 and sk.level(600)==20 and sk.level(999)==20)
            assert(not sk.valid(1.5) and not sk.valid(-1) and not sk.valid(21))
            assert(sk.value("strength","capacity",20,80)==84)
            assert(sk.value("logistics","freight_time",20,15)==12.75)
            assert(sk.percent("charisma","retail",10)==-2.5)
            assert(sk.charge(500,"commission",20)==450 and sk.charge(1,"commission",20)==1)
            assert(sk.charge(1000,"insurance",20)==950)
            assert(sk.charge(500,"debt",20)==500)
            assert(sk.retail(100,101,20)==100 and sk.retail(100,99,20)==100)
            assert(sk.retail(100,60,20)==95 and sk.retail(100,60,21)==100)
            assert(sk.retail(100,94,20)>=98.7 and sk.retail(100,94,20)<100)
        """)

    def test_progress_only_from_real_unique_purchases(self):
        self.lua("""
            function receipt(day,npc,money)
                local t=c.ticket()
                local cart={npc=npc,buy=money<0,label="bread",count=2}
                assert(not c.settled(t,day,cart,money,0))
                assert(c.settled(t,day,cart,money,-money))
                assert(not c.settled(t,day,cart,money,-money))
            end
            receipt(0,7,-999);receipt(0,7,5000);receipt(0,"local_counter",-8000)
            assert(c.charm()==0 and select(2,c.charm())==0)
            receipt(0,7,-1);assert(select(2,c.charm())==4)
            receipt(0,7,-4000);receipt(0,7,-100000);assert(select(2,c.charm())==8)
            receipt(0,8,-5000);assert(c.charm()==1 and select(2,c.charm())==15)
            receipt(1,7,-5000);assert(select(2,c.charm())==23)
            receipt(0,8,-5000);assert(select(2,c.charm())==23)
            local d=snapshot()
            receipt(2,7,-5000)
            restore(d)
            receipt(1,7,-5000)
            assert(select(2,c.charm())==23)
            for day=2,90 do receipt(day,8,-5000) end
            assert(c.charm()==20 and select(2,c.charm())==600)
            assert(lz_cashier.rate("esc_2_12_stalker_trader")==4.5)
        """)

    def test_personal_discount_vs_supply_and_resale(self):
        self.lua("""
            local m=lz_supply.new(0)
            local api=lz_supply
            api.add_shop(m,"a","l01_escape",100000)
            api.add_item(m,"a","bread",{target=1,base=1000,ask=1,bid=1.5},1)
            local g=m.shops.a.goods.bread
            g.disruption=30
            local old=api.quote(m,"a","bread","buy",true)
            m.charisma=20
            assert(not api.trade(m,old,2000,0))
            assert(api.quote(m,"a","bread","buy").delta==-1300)
            local buy=api.quote(m,"a","bread","buy",true)
            assert(buy.delta==-1250 and api.trade(m,buy,2000,0)==-1250)
            local sell=api.quote(m,"a","bread","sell",true)
            assert(sell.delta==850 and api.trade(m,sell,750,1)==850)
            assert(g.stock==1 and m.shops.a.cash==100400)
        """)

    def test_no_double_commission_or_cover_change(self):
        self.lua("""
            local a=lz_cargo.quote("wait",10000,16000,true,0)
            local b=lz_cargo.quote("wait",10000,16000,true,20)
            assert(a.cover==b.cover and a.fee==2000 and b.fee==1900)
            assert(a.total==13600 and b.total==13840)
            assert(lz_cargo.quote("instant",10000,nil,false,20).total==10000)
            local d=lz_depot
            local s={hour=10,facility={bins={}},industry={enterprise={keys={a=true,b=true}}}}
            local x=d.freight(s,"a","b","ammo",2,true)
            s.facility.charisma=20
            local y=d.freight(s,"a","b","ammo",2,true)
            assert(y.cover==x.cover and y.fee==330+math.ceil((x.fee-330)*.95))
            assert(d.freight(s,"a","b","ammo",2,false).fee==330)
        """)

    @unittest.skipUnless(os.getenv('LZ_GAME'),'needs game configs')
    def test_native_profile_price_hook_and_session_freeze(self):
        scripts=Path(os.environ['LZ_GAME'])/'scripts'
        def function(file,pattern):
            code=(scripts/file).read_text('cp1251')
            self.lua(re.search('^function '+pattern+r'\(.*?^end\b',code,re.M|re.S)[0])
        self.lua("""
            UIInventory={}
            ui_inventory={UIInventory=UIInventory}
            callbacks={}
            function RegisterScriptCallback(k,fn)callbacks[k]=fn end
            function SendScriptCallback(k,...)callbacks[k](...)end
            function dup_table(t)local u={} for k,v in pairs(t)do u[k]=v end return u end
            function IsItem()return false end
            trade_manager={get_trade_profile=function(id,k)
                if k=="cfg_ltx" then return "trade_test.ltx" end return 1 end,
                get_trade_cfg=function()return nil end,get_buy_discount=function()return .5 end,
                get_sell_discount=function()return 1 end}
            game_difficulties={get_eco_factor=function()return 1 end}
            function level.name()return "l01_escape" end
            function lz_wallet.get_day()return 0 end
            lz_patrol={factor=function()return 1.3 end}
        """)
        function('ui_inventory.script','UIInventory:TMode_InitProfile')
        function('utils_item.script','get_item_cost')
        self.lua("""return function(src)
            lz_bridge=setmetatable({},{__index=_G})
            setfenv(assert(loadstring(src)),lz_bridge)()
        end""")((sim.ROOT/'mod/gamedata/scripts/lz_bridge.script').read_bytes())
        self.lua("""
            lz_bridge.on_game_start()
            lz_market.on_game_start()
            utils_item={get_item_cost=get_item_cost}
            local ui=setmetatable({Print=function()end,CC={}},{__index=UIInventory})
            for _,k in ipairs({"actor_trade","actor_trade_bag","actor_equ","actor_belt","npc_trade","npc_trade_bag"}) do
                ui.CC[k]={}
            end
            local npc={name=function()return "trader" end,id=function()return 7 end}
            local item={cost=function()return 10000 end,section=function()return "bread" end,
                        condition=function()return 1 end}
            ui:TMode_InitProfile(npc)
            for day=1,80 do
                assert(c.settled(c.ticket(),day,{buy=true,npc=7,count=1},-5000,5000))
            end
            assert(c.charm()==20)
            assert(get_item_cost(item,ui.CC.npc_trade.trade_profile)==13000)
            ui:TMode_InitProfile(npc)
            assert(get_item_cost(item,ui.CC.npc_trade.trade_profile)==12500)
            assert(get_item_cost(item,ui.CC.npc_trade_bag.trade_profile)==12500)
            assert(get_item_cost(item,ui.CC.actor_trade.trade_profile)==5000)
            utils_item.get_item_cost=function()error("foreign profile")end
            assert(get_item_cost(item,ui.CC.npc_trade.trade_profile)==13000)
        """)
