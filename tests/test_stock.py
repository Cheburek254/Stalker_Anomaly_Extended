import os
from pathlib import Path
import re
import unittest

import test_runtime


class Stock(unittest.TestCase):
    def setUp(self):
        f = test_runtime.Runtime()
        f.setUp()
        self.run_lua = f.run_lua
        self.run_lua("""
            h=0
            lz_shelter.hour=function()return h end
            sid="esc_2_12_stalker_trader"
            get_object_story_id=function()return sid end
            stock={bandage=2,medkit=4}
            cfg={r_string_ex=function(_,tier,s)
                assert(tier=="supplies_1")
                if stock[s] then return "10, 0.8" end
            end}
            trade_manager={get_trade_profile=function(id,k)
                assert(id==7)
                return k=="current_buy_supplies" and "supplies_1" or "trade_esc.ltx"
            end,get_trade_cfg=function()return cfg end,get_buy_discount=noop,get_sell_discount=noop}
            function npc:iterate_inventory(cb)
                for k,n in pairs(stock) do
                    for i=1,n do cb(self,{section=function()return k end}) end
                end
            end
            st=lz_stock
            function visit()return st.visit(npc,{cfg="trade_esc.ltx"}) end
            function factor()return st.factor(sid,"medkit",2)end
        """)

    def test_shortage_resupply_and_replay(self):
        self.run_lua("""
            assert(st.target("10, .45")==5 and st.target("1")==1)
            assert(not st.target("3,0") and not st.target("crash"))
            assert(visit()==sid and math.abs(factor()-1.11)<1e-8)
            assert(st.factor(sid,"bandage",2)==1.1)
            h=24;visit();visit();assert(math.abs(factor()-1.31)<1e-8)
            local file={};send("save_state",file)
            stock.medkit=20;visit()
            assert(factor()==1 and st.factor(sid,"medkit",1)<.83)
            send("load_state",file)
            assert(math.abs(factor()-1.31)<1e-8)
            local cart={buy=false,npc=7,count=6,lines={bandage=2,medkit=4},shop=sid,label="*"}
            local t=c.ticket()
            assert(not c.settled(t,0,cart,25,-20) and factor()>1.3)
            assert(c.settled(t,0,cart,25,-25) and factor()==1)
            assert(not c.settled(t,0,cart,25,-25))
            assert(st.snapshot(sid).items.medkit.n==8)
            send("load_state",file)
            assert(st.snapshot(sid).items.medkit.n==4)
            send("load_state",{})
            assert(factor()==1 and not st.snapshot(sid))
        """)

    def test_notebook_and_independent_merchants(self):
        self.run_lua("""
            local x={shelves={i=1,start=0},Refresh=noop}
            local lines,buttons={},{}
            local function draw()
                lz_stock_pda.draw(x,function(_,n,s) lines[n]=s end,function(_,n,s) buttons[n]=s end)
            end
            draw();assert(not lines[4])
            visit()
            sid="zat_b30_owl_stalker_trader";h=1
            for _,s in ipairs(st.sections())do stock[s]=0 end
            visit();h=12
            draw();assert(lines[4] and lines[2]:find("11") and buttons[8])
            lz_stock_pda.action(x,8);draw();assert(x.shelves.start==10)
            lz_stock_pda.action(x,6);draw();assert(x.shelves.start==0 and lines[2]:find("12"))
            assert(st.snapshot("esc_2_12_stalker_trader").items.bandage.n==2)
            lz_stock_pda.action(x,10);assert(not x.shelves)
            sid="unknown";assert(not visit())
        """)

    @unittest.skipUnless(os.getenv("LZ_GAME"), "requires UIInventory")
    def test_real_trade_init_and_buy(self):
        src = (Path(os.environ["LZ_GAME"])/"scripts/ui_inventory.script").read_text("cp1251", errors="replace")
        self.run_lua(re.search(r"^function UIInventory:TMode_InitProfile\(npc\).*?^end\b",src,re.M|re.S)[0])
        self.run_lua("""
            function dup_table(t)local out={};for k,v in pairs(t)do out[k]=v end;return out end
            npc.name=noop
            lz_bridge.on_game_start()
            ui=setmetatable({Print=noop,GetPartner=function()return npc end,CC={},On_Item_Exchange=noop},{__index=UIInventory})
            for _,k in ipairs({"actor_trade","actor_trade_bag","actor_equ","actor_belt","npc_trade","npc_trade_bag"}) do
                ui.CC[k]={}
            end
            ui:TMode_InitProfile(npc)
            local cc=ui.CC.npc_trade
            assert(cc.trade_profile.lz_shop==sid and ui.CC.actor_belt.trade_profile.lz_shop==sid)
            cc.indx_id={[8]=1};cc.cell={250};cc.GetCell_ID=function()return 1 end
            cc.GetCellCost=function()return 250 end
            local out={}
            lz_patrol.factor=function()return 1 end
            hooks.on_get_item_cost[1](nil,item,cc.trade_profile,250,out)
            assert(math.abs(out.new_cost-275)<1e-6)
            ui:TMode_Buy()
            assert(db.actor.cash==750 and st.snapshot(sid).items.bandage.n==1)
        """)
