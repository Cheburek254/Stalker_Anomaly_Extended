import os
from pathlib import Path
import re
import unittest

import test_runtime


@unittest.skipUnless(os.getenv('LZ_GAME'), 'needs local UIInventory')
class Payment(unittest.TestCase):
    def setUp(self):
        f = test_runtime.Runtime()
        f.setUp()
        self.vm = f.lua
        self.run_lua = f.run_lua
        self.run_lua("""
            a=db.actor
            a.id=function()return 0 end
            sid="cit_killers_merc_trader_stalker"
            get_object_story_id=function(id)if id==7 then return sid end end
            online,external=true,true
            lz_comms.sync=function()return {bank=online,external=external}end
            p=lz_payment
            owner=npc
            item.parent=function()return owner end
            item.id=function()return 8 end
            now=100;time_global=function()return now end
            cc={cell={2500},indx_id={[8]=1},GetCell_ID=function()return 1 end,
                GetCellCost=function(_,n)return n end}
            moves=0
            ui=setmetatable({mode="trade",CC={npc_trade=cc,actor_trade=cc},Print=noop,GetPartner=function()return npc end,
                message_box={InitMessageBox=noop,SetText=function(_,msg)message=msg end,ShowDialog=noop}},
                {__index=UIInventory})
            function ui:On_Item_Exchange(from,to,obj)
                assert(obj==item and from==owner)
                moves=moves+1;owner=to
            end
            function seed()
                local t=c.journal()
                for code in pairs(t.lots)do t.lots[code]=300000 end
                for code in pairs(t.paper)do t.paper[code]=300000 end
                t.receipts={};t.sales=nil
                send("load_state",{living_zone=t})
                npc.cash=500000
                a.cash=0
                owner=npc;ui.lz_tender=nil;moves=0
            end
            seed()
        """)

    def test_all_known_tenders_in_native_buy_and_sell(self):
        self.run_lua("""
            local count=0
            for i=1,lz_traders.count() do
                sid=lz_traders.at(i).id
                for index,t in ipairs(p.list(sid)) do
                    local code,method=t.code,t.method
                    assert(lz_traders.accepts(sid,method,code))
                    seed();p.select(ui,index-1)
                    if method=="cash" and code=="RUB" then
                        a.cash=3000
                        ui:TMode_Buy();ui:TMode_Sell()
                        assert(moves==2 and a.cash==3000 and npc.cash==500000)
                    else
                        local n=p.units(code,0,2500,true)
                        local back=p.units(code,0,2500,false)
                        local start=p.holding(method,code)
                        ui:TMode_Buy()
                        assert(moves==0 and a.cash==0 and ui.lz_tender.pending)
                        ui:TMode_Buy()
                        assert(owner==a and moves==1 and p.holding(method,code)==start-n and a.cash==0)
                        ui:TMode_Buy()
                        assert(moves==1)
                        ui:TMode_Sell();ui:TMode_Sell()
                        assert(moves==2 and owner==npc and a.cash==0 and npc.cash==500000)
                        assert(p.holding(method,code)==start-n+back and back<=n)
                        local j=c.journal()
                        assert(#j.receipts==2 and j.receipts[2].tender==code and j.receipts[2].channel==method)
                        assert(c.proceeds(0,14)==math.floor(back*lz_wallet.lot_value(code,0)))
                    end
                    count=count+1
                end
            end
            assert(count>120)
        """)

    def test_decline_stale_cash_and_changed_basket(self):
        self.run_lua("""
            ui:TMode_Buy()
            now=20101;ui:TMode_Buy();assert(moves==0)
            cc.cell={4800};ui:TMode_Buy();assert(moves==0)
            local dump={}
            send('save_state',dump);send('load_state',dump)
            ui:TMode_Buy();assert(moves==0)
            assert(ui.lz_tender.pending.total==4800)
            owner=a;ui:TMode_Buy()
            assert(not ui.lz_tender.pending and moves==0)
            owner=npc
            local q=c.journal()
            q.paper.USD=0;send('load_state',{living_zone=q})
            a.cash=500000
            ui:TMode_Buy();ui:TMode_Buy()
            assert(a.cash==500000 and moves==0)
        """)

    def test_network_offline_insert_and_tiny_lot(self):
        self.run_lua("""
            p.select(ui,2)
            ui:TMode_Buy()
            assert(ui.lz_tender.pending.code=='BTC')
            external=false
            ui:TMode_Buy()
            assert(not ui.lz_tender.pending and moves==0)
            p.select(ui,-1)
            online=false
            ui:TMode_Buy()
            assert(not ui.lz_tender.pending)
            online=true
            ui:TMode_Buy();ui:TMode_Buy()
            assert(moves==1 and not ui.lz_tender.pending)
            cc.cell={1}
            ui:TMode_Sell();ui:TMode_Sell()
            assert(owner==a and moves==1)
        """)

    def test_noop_error_and_reentrant_payments(self):
        self.run_lua("""
            local function tender(original)
                return p.process(ui,lz_catalog.cart(ui,true),original)
            end
            tender(noop);tender(noop)
            assert(a.cash==0 and c.cash("USD")==300000 and #c.journal().receipts==0)
            tender(noop)
            local ok=pcall(tender,function()
                assert(not c.exchange(c.ticket(),0,'USD',1,-100))
                error("abort")
            end)
            assert(not ok and c.current(c.ticket()) and c.cash("USD")==300000 and a.cash==0)
            ui:TMode_Buy();ui:TMode_Buy()
            assert(moves==1)
        """)

    def test_price_and_currency_key(self):
        path = Path(os.environ["LZ_GAME"])/"scripts/ui_inventory.script"
        body = re.search(r'^function UIInventory:TMode_UpdatePrice\(.*?^end\b',
                         path.read_text('cp1251', errors='replace'), re.S | re.M)
        self.run_lua(body[0])
        self.run_lua("""
            ui_events={WINDOW_KEY_RELEASED=2};DIK_keys={DIK_V=77}
            local callbacks={TMode_UpdatePrice=UIInventory.TMode_UpdatePrice,OnKeyboard=noop,Reset=noop}
            p.install(callbacks)
            local text={SetText=function(_,s)caption=s end}
            callbacks.TMode_UpdatePrice(ui,text,{Enable=noop},"npc_trade")
            assert(caption:find("USD"))
            assert(callbacks.OnKeyboard(ui,77,2))
            assert(ui.lz_tender.index==2 and p.label(ui))
            callbacks.Reset(ui)
            assert(not ui.lz_tender)
        """)
