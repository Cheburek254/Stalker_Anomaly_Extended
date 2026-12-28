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
            local t=c.ticket()
            assert(c.exchange(t,0,db.actor,"USD",1,-104))
            assert(not c.exchange(t,0,db.actor,"USD",1,-104))
            local save={}
            send("save_state",save)
            local stale=c.ticket()
            assert(c.exchange(stale,0,db.actor,"USD",-1,99))
            send("load_state",save)
            db.actor.cash=896
            assert(not c.exchange(stale,0,db.actor,"USD",-1,99))
            assert(c.balance("USD")==1 and db.actor.cash==896)
            assert(#c.journal().receipts==1 and c.journal().earned==0)
            send("load_state",{})
            assert(c.balance("USD")==0 and #c.journal().receipts==0)
        """)

    def test_rejections(self):
        self.run_lua("""
            local t=c.ticket()
            assert(not c.exchange(t,0,db.actor,"EUR",-1,102))
            assert(not c.exchange(t,0,db.actor,"USD",10,-1050))
            assert(not c.exchange(t,0,db.actor,"BTC",0.5,-50))
            db.actor.give_money=noop
            assert(not c.exchange(t,0,db.actor,"BTC",1,-95))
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
            assert(db.actor.cash==896 and c.balance("USD")==1)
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
