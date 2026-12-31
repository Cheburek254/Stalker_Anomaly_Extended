import json
import os
from pathlib import Path
import re
import unittest

import test_front
import test_runtime
from family32 import FILE, STARTS, render


class Family(unittest.TestCase):
    def setUp(self):
        f = test_runtime.Runtime()
        f.setUp()
        self.vm = f.lua
        self.run_lua = f.run_lua
        self.run_lua("""
            h=0
            lz_shelter.hour=function()return h end
            side="stalker"
            get_actor_true_community=function()return side end
            net=true
            lz_comms.status=function()return {bank=net}end
            db.actor.cash=600000
            f=lz_family
            hooks.actor_on_first_update=nil;hooks.npc_on_death_callback=nil
            local register=RegisterScriptCallback
            RegisterScriptCallback=function(k,cb)
                if k=="actor_on_first_update" or k=="npc_on_death_callback" then register(k,cb) end
            end
            f.on_game_start();RegisterScriptCallback=register
            function start()
                assert(f.confirm(f.offer('start')))
                assert(f.record("job",3000) and f.record("job",9000))
            end
        """)

    def test_origins_and_choice(self):
        entries = json.loads(STARTS.read_text('utf8'))
        self.assertEqual(FILE.read_bytes().replace(b'\r\n', b'\n'), render(entries))
        self.assertEqual(len(entries), 12)
        for entry in entries:
            self.vm.globals().side = entry['id']
            self.run_lua("""
                send("load_state",{})
                h=24
                local q=f.offer("start")
                assert(f.confirm(q) and not f.confirm(q) and not f.offer("free"))
                assert(not f.record('job',0))
                f.record('job',500)
                h=48
                assert(#f.view().family.dues==0)
                f.record('job',900)
                local s=f.view()
                assert(s.family.original==lz_debtor.profile(side))
                assert(s.family.dues[1].at==48+168 and s.family.dues[3].at==48+1008)
                side='bandit'
                assert(f.view().origin==s.origin)
            """)

    def test_payment_rollback_and_replay(self):
        self.run_lua("""
            start()
            h=168
            assert(lz_credit.arrears(f.view(),"family")==80000)
            local q=f.offer("family",5,"cash")
            assert(q.amount==80000)
            local give=db.actor.give_money
            db.actor.give_money=noop
            assert(not f.confirm(q) and f.view().family.paid==0)
            db.actor.give_money=give
            assert(f.confirm(q) and not f.confirm(q))
            assert(db.actor.cash==520000 and f.view().family.paid==80000)
            assert(c.journal().receipts[1].channel=="cash")
            local old=f.offer('family',6,'cash')
            local d={}
            send('save_state',d);send('load_state',d)
            assert(not f.confirm(old))
            assert(f.confirm(f.offer("family",6,"cash")))
            assert(not f.offer("family",1,"cash") and db.actor.cash==120000)
        """)

    def test_network_loss_and_available_counters(self):
        self.run_lua("""
            start()
            assert(c.transfer(c.ticket(),0,'esc_2_12_stalker_trader','RUB',-5000,0))
            local q=f.offer("family",2,"bank")
            net=false
            assert(not f.confirm(q) and c.balance("RUB")==5000)
            h=20
            assert(f.view().clock==20)
            local names={}
            for i=1,lz_traders.count() do
                local id=lz_traders.at(i).id
                if lz_cashier.rate(id) then names[#names+1]=id end
            end
            assert(#names==7)
            for i=1,7 do
                get_object_story_id=function()return names[i] end
                send("npc_on_death_callback",npc)
                send("npc_on_death_callback",npc)
                assert(f.view().open==(i<7))
            end
            h=200
            assert(f.view().clock==20)
            net=true
            assert(f.confirm(f.offer("family",2,"bank")))
            assert(c.balance("RUB")==0 and f.view().family.paid==5000)
        """)

    def test_pda_and_observed_merchants(self):
        self.run_lua("""
            local w={Refresh=function(self,msg)lz_family_pda.draw(self,noop,noop,msg)end}
            local act=lz_pda.UILZFinance.Action
            act(w,14);act(w,7);act(w,9);act(w,6);act(w,10)
            assert(w.family.page==2 and f.view().family)
            assert(c.settled(c.ticket(),0,{count=1,buy=false,npc=7,label='af_medusa'},5000,-5000))
            assert(c.settled(c.ticket(),0,{count=1,buy=true,npc=7,label='bandage'},-500,500))
            assert(f.view().weeks[0]==4000 and f.view().jobs==0)
        """)

    @unittest.skipUnless(os.getenv('LZ_GAME'), 'needs local task_manager')
    def test_real_task_callback_counts_only_paid_completion(self):
        src = (Path(os.environ['LZ_GAME'])/'scripts/task_manager.script').read_text('cp1251', errors='replace')
        fn = re.search(r'^function task_callback\(tsk, state\).*?^end\b', src, re.M | re.S)
        self.run_lua(fn[0])
        self.run_lua("""
            task={completed=3,fail=2}
            game_statistics={increment_statistic=noop}
            load_var=noop;save_var=noop
            game.get_game_time=noop
            local tm={task_info={}}
            get_task_manager=function()return tm end
            task_manager={get_task_manager=get_task_manager,task_callback=task_callback}
            send("actor_on_first_update")
            send("actor_on_first_update")
            local tsk={get_id=function()return 'a' end}
            local function complete(amount)
                tm.task_info.a={give_reward=function()db.actor:give_money(amount)end}
                task_manager.task_callback(tsk,task.completed)
                task_manager.task_callback(tsk,task.completed)
            end
            complete(0);complete(2200);complete(3100)
            assert(f.view().jobs==2 and f.view().totals.job==5300)
        """)
