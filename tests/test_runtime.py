"""LuaJIT tests. Set LZ_GAME to a local unpack of Anomaly for UI integration tests."""
import os
from pathlib import Path
import re
import unittest

from lupa.luajit21 import LuaRuntime

SCRIPTS = Path(__file__).resolve().parents[1] / "mod/gamedata/scripts"
GAME = os.getenv("LZ_GAME")

class Runtime(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(encoding="cp1251")
        self.run_lua = self.lua.execute
        self.run_lua("""
            function noop() end
            printf=noop
            function class(name) return function() _G[name]={} end end
            hooks={}
            function RegisterScriptCallback(name,callback)
                hooks[name]=hooks[name] or {}
                table.insert(hooks[name],callback)
            end
            function send(name,data)
                for _,fn in ipairs(hooks[name]) do fn(data) end
            end
            function person(cash)
                return {cash=cash, money=function(p) return p.cash end,
                    give_money=function(p,n) p.cash=p.cash+n end,
                    alive=function() return true end}
            end
            db={actor=person(1000)}
            npc=person(500)
            function npc:id() return 7 end
            item={section=function() return "bandage" end}
            level={present=function() return false end,
                   object_by_id=function(id) return ({[7]=npc,[8]=item})[id] end}
            UIInventory={}
            ui_inventory={UIInventory=UIInventory}
            game={translate_string=tostring}
            game_object={enemy=1}
            level.name=function() return "l01_escape" end
            function get_story_object(id)
                if id=="esc_2_12_stalker_trader" then return npc end
            end
            distance=2
            function npc:relation() return 0 end
            function npc:position() return {distance_to=function() return distance end} end
            db.actor.position=noop
            function UIInventory:UpdateCharacter() end
            pda_dynamic_tabs={register=function(caption,fn,after)
                assert(after=="eptTasks")
                if caption=="st_lz_armory" then return "ept_dynamic_2" end
                if caption=="st_lz_home_tab" then return "ept_dynamic_3" end
                assert(caption=="st_lz_finance")
                return "ept_dynamic_1"
            end}
        """)
        if GAME:
            path = Path(GAME)/"scripts/ui_inventory.script"
            src = path.read_text("cp1251", errors="replace")
            for name in ("Buy","Sell"):
                body = re.search(r"^function UIInventory:TMode_"+name+r"\(\).*?^end\b", src, re.M | re.S)
                self.assertIsNotNone(body)
                self.run_lua(body[0])
        loader = self.lua.eval("""function(name,s)
            local env=setmetatable({},{__index=_G})
            _G[name]=env
            setfenv(assert(loadstring(s,name)),env)()
        end""")
        paths = sorted(SCRIPTS.glob("lz_*.script"))
        for path in paths:
            loader(path.stem, path.read_bytes())
        for path in paths:
            start = self.lua.globals()[path.stem].on_game_start
            if start:
                start()
        self.run_lua("c=lz_core; send('load_state',{})")

    def test_exchange_reload_and_replay(self):
        self.run_lua("""
            assert(lz_cashier.confirm(lz_cashier.offer("RUB",3,false)))
            local t=c.ticket()
            assert(c.exchange(t,0,"USD",1,-104))
            assert(not c.exchange(t,0,"USD",1,-104))
            local save={}
            send("save_state",save)
            local stale=c.ticket()
            assert(c.exchange(stale,0,"USD",-1,99))
            send("load_state",save)
            assert(not c.exchange(stale,0,"USD",-1,99))
            assert(c.balance("USD")==1 and c.balance("RUB")==896 and db.actor.cash==0)
            assert(#c.journal().receipts==2 and c.journal().earned==0)
            send("load_state",{})
            assert(c.balance("USD")==0 and #c.journal().receipts==0)
        """)

    def test_rejections(self):
        self.run_lua("""
            local t=c.ticket()
            assert(not c.exchange(t,0,"EUR",-1,102))
            assert(not c.exchange(t,0,"USD",10,-1050))
            assert(not c.exchange(t,0,"BTC",0.5,-50))
            db.actor.give_money=noop
            assert(not lz_cashier.confirm(lz_cashier.offer("RUB",2,false)))
            assert(not c.settled(t,0,{buy=true,count=1},-100,90))
            assert(db.actor.cash==1000 and c.current(t) and c.balance("BTC")==0)
        """)

    def test_receipt_limit(self):
        self.run_lua("""
            local cart={count=1,buy=false,label="bread",npc=7}
            local first=c.ticket()
            for i=1,50 do assert(c.settled(c.ticket(),i,cart,50,-50)) end
            assert(#c.journal().receipts==32 and c.journal().earned==2500)
            assert(not c.settled(first,51,cart,50,-50))
        """)

    def test_wallet_and_history(self):
        self.run_lua("""
            assert(lz_cashier.confirm(lz_cashier.offer("RUB",3,false)))
            level.present=function() return true end
            level.get_start_time=noop
            actor_menu={get_last_mode=function() return 0 end}
            pda={dialog_closed=true}
            function device() return {is_paused=function() return false end} end
            Check_UI=function() return true end
            Overlapped_UI=function() return false end
            ui_events={WINDOW_KEY_PRESSED=1}
            DIK_keys={DIK_B=2,DIK_RETURN=3,DIK_TAB=4}
            GetARGB=noop
            local w=setmetatable({index=1,size_index=1,lines={}},{__index=UILZWallet})
            for i=1,14 do w.lines[i]={SetTextColor=noop,SetText=function(l,s) l.text=s end} end
            w:OnKeyboard(2,1)
            w:OnKeyboard(3,1)
            w:OnKeyboard(3,1)
            assert(db.actor.cash==0 and c.balance("RUB")==896 and c.balance("USD")==1)
            w:OnKeyboard(4,1)
            assert(w.lines[3].text:find("USD") and w.lines[3].text:find("104"))
        """)

    @unittest.skipUnless(GAME, "set LZ_GAME to extracted gamedata")
    def test_native_trade(self):
        self.run_lua("""
            local cc={cell={250},indx_id={[8]=1},GetCell_ID=function() return 1 end,
                      GetCellCost=function(_,price) return price end}
            local ui=setmetatable({CC={npc_trade=cc,actor_trade=cc},Print=noop,
                GetPartner=function() return npc end,
                message_box={InitMessageBox=noop,SetText=noop,ShowDialog=noop}},
                {__index=UIInventory})
            local owner,moves=npc,0
            function ui:On_Item_Exchange(src,dst,obj)
                assert(obj==item and owner==src)
                owner,moves=dst,moves+1
            end
            local first=c.ticket()
            local cart=lz_catalog.cart(ui,true)
            ui:TMode_Buy()
            assert(owner==db.actor and moves==1 and db.actor.cash==750 and npc.cash==750)
            local save={}
            send("save_state",save)
            send("load_state",save)
            assert(not c.settled(first,0,cart,-250,250))
            local j=c.journal()
            assert(j.spent==250 and #j.receipts==1 and j.receipts[1].label=="bandage")
            assert(moves==1 and db.actor.cash==750 and npc.cash==750)
            ui:TMode_Sell()
            assert(c.journal().earned==250 and owner==npc and db.actor.cash==1000)
            cc.cell={1500}
            ui:TMode_Buy()
            assert(moves==2 and #c.journal().receipts==2)
        """)

    @unittest.skipUnless(GAME, "needs Anomaly 1.5.3")
    def test_grid_before_native_payment_and_journal(self):
        self.run_lua("""
            local cc={cell={250},indx_id={[8]=1},GetCell_ID=function() return 1 end,
                      GetCellCost=function(_,price) return price end}
            local ui=setmetatable({CC={npc_trade=cc},Print=noop,GetPartner=function()return npc end,
                message_box={InitMessageBox=noop,SetText=noop,ShowDialog=noop}},{__index=UIInventory})
            local moves=0
            function ui:On_Item_Exchange(src,dst,obj)
                assert(obj==item and src==npc and dst==db.actor)
                moves=moves+1
            end
            local w=5
            function SYS_GetParam(_,k,f,def)
                if f=="inv_grid_width" then return w end
                return def
            end
            IsAmmo=noop
            IsItem=noop
            actor_menu={set_msg=noop}
            function item:id() return 8 end
            function item:weight() return 1 end
            function item:condition() return 1 end
            local a=db.actor
            a.item_in_slot=noop
            a.iterate_ruck=noop
            a.iterate_belt=noop
            function a:get_actor_max_weight() return 20 end
            function a:get_total_weight() return 0 end
            function a:cast_Actor() return {conditions=function() return {BoosterForEach=noop} end} end
            lz_ruck.install()
            ui:TMode_Buy()
            assert(a.cash==1000 and npc.cash==500 and moves==0 and #c.journal().receipts==0)
            w=1
            cc.cell={1500}
            ui:TMode_Buy()
            assert(a.cash==1000 and moves==0 and #c.journal().receipts==0)
            cc.cell={250}
            ui:TMode_Buy()
            assert(a.cash==750 and npc.cash==750 and moves==1 and #c.journal().receipts==1)
        """)

    def test_cashier_and_fees(self):
        self.run_lua("""
            local d=lz_cashier
            assert(d.confirm(d.offer("RUB",2,false)))
            assert(c.balance("RUB")==500 and c.cash("RUB")==500)
            local q=d.offer("RUB",1,true)
            assert(q.fee==5)
            distance=5
            assert(not d.confirm(q))
            distance=2
            q.fee=0
            assert(not d.confirm(q))
            q=d.offer("RUB",1,true)
            assert(d.confirm(q) and not d.confirm(q))
            assert(c.balance("RUB")==400 and c.cash("RUB")==595)
            assert(c.exchange(c.ticket(),0,"USD",1,-104))
            local usd=d.offer("USD",1,true)
            assert(usd.fee==6 and d.confirm(usd))
            assert(c.cash("USD")==1 and c.balance("USD")==0 and c.cash("RUB")==589)
            assert(d.confirm(d.offer("USD",1,false)) and c.cash("USD")==0)
            assert(c.balance("USD")==1 and c.cash("RUB")==589)
            assert(not d.offer("EUR",1,true) and not d.offer("BTC",1,true))
            assert(c.cash("ETH")==nil and c.cash("BTC")==nil)
        """)

    def test_migration_and_traders(self):
        self.run_lua("""
            local old=c.journal()
            old.schema=1;old.lots.RUB=nil;old.lots.BTC=1;old.paper=nil
            send("load_state",{living_zone=old})
            assert(c.balance("BTC")==1 and c.cash("USD")==0 and c.balance("RUB")==0)
            local t=lz_traders
            assert(t.count()==66 and t.accepts("esc_2_12_stalker_trader","cash","USD"))
            assert(not t.accepts("esc_2_12_stalker_trader","bank","USD"))
            local desks=0
            for i=1,t.count() do
                local r=t.at(i)
                assert(not t.accepts(r.id,"cash","BTC") and not t.accepts(r.id,"cash","ETH"))
                if r.desk~="" then desks=desks+1;assert(lz_cashier.rate(r.id)) end
            end
            assert(desks==7)
        """)

    def test_pda_controls_and_inventory(self):
        self.run_lua("""
            function widget()
                return {SetText=function(o,s) o.text=s end,SetTextColor=noop,SetFont=noop,
                  SetWndSize=noop,SetWndPos=noop,Show=noop,TextControl=function(o)return o end,
                  GetWndPos=function() return {x=17} end}
            end
            function CScriptXmlInit()
                return {ParseFile=noop,InitFrame=widget,InitTextWnd=widget,Init3tButton=widget}
            end
            utils_ui={get_utils_xml=CScriptXmlInit}
            Frect=function() return {set=noop} end
            vector2=Frect;super=noop;GetARGB=noop;GetFontLetterica16Russian=noop
            ui_events={BUTTON_CLICKED=1}
            local w=setmetatable({Register=noop,AddCallback=noop,SetWndRect=noop},{__index=UILZFinance})
            w:__init()
            w:Refresh()
            w.actions[2]();w.actions[8]();w.actions[9]()
            assert(w.pending and db.actor.cash==1000)
            w.actions[10]()
            assert(db.actor.cash==500 and c.balance("RUB")==500)
            w.actions[1]();w.actions[3]();w.actions[4]()
            for i=1,6 do w.actions[6]() end
            assert(w.offset==60)
            local inv={player_community=widget(),player_icon=widget(),player_money=widget(),xml=CScriptXmlInit()}
            UIInventory.UpdateCharacter(inv)
            assert(inv.lz_info.text:find("500") and inv.player_money.text:find("500"))
        """)
