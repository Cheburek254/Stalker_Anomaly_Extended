import os
from pathlib import Path
import re
import unittest
import test_runtime


class Network(unittest.TestCase):
    def setUp(self):
        f=test_runtime.Runtime()
        f.setUp()
        self.vm=f.lua
        self.lua=f.run_lua
        self.lua("""
            net=lz_network; s=net.new();radio=lz_comms;desk=lz_cashier; bank=lz_bank
            h=0;map="l01_escape"; storm=false
            function level.name()return map end
            function level.present()return true end
            function level.get_start_time()return 0 end
            game.get_game_time=function()return {diffSec=function()return h*3600 end}end
            surge_manager={is_started=function()return storm end}
            function snap()local d={};send("save_state",d);return d end
            function step()return radio.sync()end
            function setup()
                db.actor.cash=10000
                actor_menu={get_last_mode=function()return 0 end}
                pda={dialog_closed=true}
                function device()return {is_paused=function()return false end}end
                Check_UI=function()return true end;Overlapped_UI=function()return false end
            end
        """)

    def test_all_live_posts_one_pass(self):
        self.lua("""
            local map={}
            for k in pairs(lz_roads.points)do
                map[k]={owner="bandit",until_hour=30,hot=50}
            end
            send("load_state",{lz_roads=map})
            relation_registry={community_relation=function(a,b)return a==b and 0 or -2000 end}
            for _,hour in ipairs({0,29,30,49,50})do
                h=hour
                local roads=lz_patrol.risks()
                for _,k in ipairs(net.regions)do
                    assert((roads[k] or 0)==lz_patrol.status(k))
                end
                if h==0 then assert(roads.l01_escape==30)
                elseif h==30 then assert(roads.l01_escape==12)
                elseif h==50 then assert(not next(roads)) end
            end
            send("load_state",{})
            assert(not next(lz_patrol.risks()))
        """)

    def test_graph_42_days_paths_and_weather(self):
        self.lua("""
            local stats={}
            for hour=0,1007 do
                for _,k in ipairs(net.regions) do
                    local v=net.reach(s,k,hour,{},false,0)
                    assert(v.map==k and v.zone==not v.down)
                    assert(v.bank==(v.bank_path~=nil) and v.external==(v.path~=nil))
                    if v.path then assert(v.path[1]==k) end
                    if v.bank_path then assert(v.bank_path[1]==k) end
                    assert(net.permits(v,"USD")==v.bank and net.permits(v,"BTC")== (v.bank and v.external))
                    stats[v.reason]=true
                end
            end
            assert(stats.bank and stats.external and stats.zone and stats.full and stats.down)
            assert(net.reach(s,"labx8",0,{},false,3).reason=="dark")
            assert(net.reach(s,"l01_escape",0,{},true,3).reason=="storm")
            local x={l01_escape=30}
            local v=net.reach(s,"l01_escape",0,x,false,0)
            assert(v.down and not v.zone and net.repair(s,v) and not net.repair(s,v))
            assert(net.reach(s,"l01_escape",23,x,false,0).zone)
            assert(not net.reach(s,"l01_escape",24,x,false,0).zone)
            assert(net.reach(s,"l01_escape",24,x,false,1).zone)
        """)

    @unittest.skipUnless(os.getenv('LZ_GAME'),'needs game levels')
    def test_map_names(self):
        cfg=(Path(os.environ['LZ_GAME'])/'configs/game_levels.ltx').read_text('cp1251')
        names=set(re.findall(r'(?m)^\s*name\s*=\s*(\w+)',cfg))
        surface=set(self.vm.globals().net.regions.values())
        self.assertEqual(len(surface),24)
        self.assertEqual(names-surface,{x for x in names if re.match(r'l\d+u_|labx8|jupiter_underground|fake_start',x)})
        self.assertFalse(surface-names)

    def test_queued_deposit_save_and_retry(self):
        self.lua("""
            setup()
            local q=desk.offer("RUB",3,false)
            storm=true
            assert(not desk.confirm(q) and db.actor.cash==10000)
            q=desk.offer("RUB",3,false)
            assert(q.offline and desk.confirm(q) and not desk.confirm(q))
            assert(db.actor.cash==9000 and c.balance("RUB")==0 and c.pending()==1)
            assert(not desk.offer("RUB",1,true))
            local d=snap()
            send("load_state",d);step();assert(c.balance("RUB")==0)
            h=7;storm=false;step();step()
            assert(c.balance("RUB")==1000 and c.pending()==0 and db.actor.cash==9000)
            local j=c.journal()
            assert(#j.receipts==2 and j.receipts[2].reference==j.receipts[1].id)
            send("load_state",snap());step();assert(c.balance("RUB")==1000)
        """)

    def test_nontrusted_branch_and_exhaustion(self):
        self.lua("""
            map="l08_yantar";storm=true
            get_story_object=function(id)if id=="yan_stalker_sakharov" then return npc end end
            assert(not desk.offer("RUB",1,false))
            storm=false
            local id="yan_stalker_sakharov"
            assert(bank.available(id,"RUB",0,true)==80000)
            bank.change(id,"RUB",-80000)
            assert(not desk.offer("RUB",1,true))
            assert(bank.available(id,"RUB",2,false)==0)
            send("load_state",snap())
            assert(bank.available(id,"RUB",2,true)==40000)
            assert(bank.available(id,"RUB",2,true)==40000)
            assert(bank.available(id,"RUB",3,true)==80000)
        """)

    def test_bank_only_and_unchanged_quotes(self):
        self.lua("""
            setup()
            assert(desk.confirm(desk.offer("RUB",4,false)))
            local usd=lz_wallet.offer(1,1,true)
            storm=true;lz_wallet.settle(usd)
            assert(c.balance("USD")==0 and c.balance("RUB")==5000)
            storm=false;map="l07_military"
            assert(step().bank and not step().external)
            lz_wallet.settle(lz_wallet.offer(4,1,true))
            assert(c.balance("BTC")==0)
            lz_wallet.settle(lz_wallet.offer(1,1,true))
            assert(c.balance("USD")==1)
            assert(not lz_builds.online(map))
            map="l01_escape";assert(lz_builds.online(map))
        """)

    def test_mail_queue_internet_reconnect_and_archive(self):
        self.lua("""
            map="labx8"
            assert(radio.send("family") and not radio.send("family"))
            assert(not radio.mail()[1].sent)
            h=10;map="l01_escape";step()
            local saved=snap()
            assert(saved.lz_network.mail[1].eta==18)
            send("load_state",saved)
            h=20;storm=true;step();assert(not radio.mail()[1].read_at)
            storm=false;step();assert(radio.mail()[1].read_at==20)
            h=21;step();assert(radio.mail()[1].read_at==20 and not radio.send("family"))
            for day=1,28 do
                h=day*24;assert(radio.send("market"));h=h+6;step()
            end
            assert(#radio.mail()==24 and radio.mail()[24].payload:find("USD"))
        """)

    def test_service_rollback_courier_and_repair(self):
        self.lua("""
            setup();storm=true
            assert(radio.send("family"))
            local q=radio.offer("courier",1)
            distance=9;assert(not radio.confirm(q));distance=4
            assert(radio.confirm(q) and not radio.confirm(q))
            assert(db.actor.cash==9550 and radio.mail()[1].eta==18)
            storm=false;map="l07_military";h=18;step()
            assert(radio.mail()[1].read_at==18)
            h=0;map="l09_deadcity"
            assert(step().down)
            q=radio.offer("repair")
            local pay=db.actor.give_money;db.actor.give_money=noop
            assert(not radio.confirm(q) and step().down)
            db.actor.give_money=pay
            assert(radio.confirm(q) and not radio.confirm(q) and db.actor.cash==8650)
            assert(step().zone)
        """)

    def test_pda_and_local_requests(self):
        self.lua("""
            map="l10_radar"
            local w={net={page=1,map=1,topic=1,offset=0},lines={}}
            function w:Refresh(msg)
                lz_network_pda.draw(self,function(w,n,v)w.lines[n]=v end,noop,msg)
            end
            w:Refresh()
            local click=lz_network_pda.action
            click(w,6);click(w,8);click(w,10)
            assert(w.net.page==3 and radio.mail()[1].topic=="roads")
            h=1;w:Refresh();assert(radio.mail()[1].payload)
        """)
