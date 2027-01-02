import os
from pathlib import Path
import sys
import unittest
import test_runtime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import special27


class Orders(unittest.TestCase):
    def setUp(self):
        f=test_runtime.Runtime()
        f.setUp()
        self.lua=f.run_lua
        self.lua("""
            api=lz_orders;s=api.new();o=lz_special;c=lz_core;x=lz_special_pda.new()
            env={h=0,unit=100,risk=0,locked={},charm=0,logistics=0,crypto=true}
            h=0;map="pripyat";items=0
            info={}
            width,height,mass,free,pack=2,1,1.925,100,"itm_backpack"
            function SYS_GetParam(_,_,k,default)
                return ({inv_grid_width=width,inv_grid_height=height,inv_weight=mass})[k] or default
            end
            db.actor.iterate_ruck=noop
            lz_ruck.current=function()return lz_grid.build(lz_grid.shape(pack),{}) end
            lz_ruck.available=function()return free end
            function db.actor:has_info(k)return info[k] end
            function db.actor:give_info_portion(k)info[k]=true end
            function db.actor:disable_info_portion(k)info[k]=nil end
            level.name=function()return map end
            lz_shelter.hour=function()return h end
            get_story_object=function(id)if not away then return npc end end
            ini_sys={section_exist=function()return true end}
            ui_item={get_sec_name=tostring}
            function alife_create(sec,a,b)
                assert(b and a==db.actor)
                if fail then return end
                items=items+1;last=sec;return {}
            end
            function save()
                local d={};send("save_state",d);return d
            end
            function start()
                local d=save()
                d.living_zone.paper.USD=5000
                d.living_zone.lots.ETH=5000
                send("load_state",d)
            end
        """)

    @unittest.skipUnless(os.getenv('LZ_GAME'),'needs game tables')
    def test_vanilla_dialogues_and_resale_sweep(self):
        rows=special27.audit(Path(os.environ['LZ_GAME']))
        self.assertEqual(len(rows),18)
        self.assertEqual(special27.generate(rows),special27.OUT.read_text("ascii"))
        for r in rows:
            self.assertGreaterEqual(r["price"],r["vanilla"])
            self.assertGreater(r["price"],r["bid"])

    def test_pickup_space_rechecked_after_quote(self):
        self.lua("""
            start()
            assert(o.confirm(o.offer("buy",x)))
            h=48
            local bill=o.offer("issue")
            local before=c.cash("USD")
            free=.2
            local ok,why=o.confirm(bill)
            assert(not ok and why=="heavy" and items==0 and c.cash("USD")==before)
            free=100;pack=nil
            ok,why=o.confirm(bill)
            assert(not ok and why=="full" and items==0 and c.cash("USD")==before)
            pack="itm_backpack";assert(o.confirm(bill) and items==1)
            assert(not o.confirm(bill))
            mass=1;free=2
            assert(lz_ruck.accepts({"part","part"}))
            assert(not lz_ruck.accepts({"part","part"},.1))
            assert(not lz_ruck.accepts({"part","part","part"}))
        """)

    def test_last_mile_delivery_and_damaged_route(self):
        self.lua("""
            start()
            site=2;boxid=90
            box={id=function()return boxid end}
            lz_home.here=function()return site end
            local room={owned=true,box={id=90},report={rows={}}}
            lz_home.get=function()return room end
            lz_shelter.box=function()return box end
            lz_shelter.scan=function()return true end
            lz_comms.status=function()return {zone=signal}end
            lz_patrol.status=function()return blocked and 30 or 0 end
            function alife_create(sec,parent,inside)
                assert(parent==box and inside)
                if fail then return end
                items=items+1;return {}
            end
            assert(o.confirm(o.offer("buy",x)))
            h=48;assert(not o.offer("courier"))
            signal=true
            local q=o.offer("courier")
            blocked=true;assert(not o.confirm(q))
            local q2=o.offer("courier")
            assert(o.confirm(q2) and not o.confirm(q2))
            assert(not o.offer("issue") and not o.offer("reroute") and not o.offer("courier"))
            local d=save();send("load_state",d)
            h=95;blocked=false;assert(not o.offer("issue"))
            h=96;blocked=true;assert(not o.offer("issue"))
            blocked=false;free=0
            local bill=o.offer("issue")
            assert(bill.n==o.active().balance+math.ceil(o.active().total*.1))
            local funds=c.cash("USD")
            boxid=91;assert(not o.confirm(bill))
            boxid=90;site=1;assert(not o.confirm(bill))
            site=2;fail=true;assert(not o.confirm(bill) and c.cash("USD")==funds and items==0)
            fail=false;assert(o.confirm(bill) and items==1 and c.cash("USD")==funds-bill.n)
            assert(not o.active() and not o.confirm(bill))
        """)

    def test_return_to_original_counter(self):
        self.lua("""
            start()
            lz_home.here=function()return 1 end
            lz_shelter.box=function()return npc end
            lz_comms.status=function()return {zone=true}end
            assert(o.confirm(o.offer("buy",x)))
            h=48;assert(o.confirm(o.offer("courier")))
            local a=o.active()
            h=a.courier.eta+72
            local q=o.offer("issue")
            assert(q and not q.site and q.n==a.balance+api.storage(a,h))
            assert(not o.offer("courier") and o.confirm(q) and items==1)
        """)

    def test_exact_or_budget_and_price_floor(self):
        self.lua("""
            for i=1,18 do
                x.item=i
                for _,route in ipairs(api.routes) do
                    x.route=route;x.insured=route~="pickup"
                    for _,rate in ipairs({75,100,150}) do
                        env.unit=rate
                        local q=api.quote(s,x,env)
                        assert(q.item==i and q.deposit+q.balance==q.total)
                        assert(q.total*rate>lz_special_catalog.items[i].bid and q.eta>=48)
                    end
                end
            end
            x.source=2;x.route="pickup";x.insured=false;x.item=1;x.budget=1
            env.unit=100
            local q=api.quote(s,x,env)
            assert(q.item==2 and q.price<=25000 and q.eta==96)
            x.item=4;assert(not api.quote(s,x,env))
            x.item=18;x.budget=8;assert(not api.quote(s,x,env))
        """)

    def test_insurance_hold_claim_and_redirect(self):
        self.lua("""
            x.route="cordon";x.express=true;x.insured=true
            local q=api.quote(s,x,env)
            assert(q.eta==96 and q.dispatch==24 and q.premium>0)
            assert(api.accept(s,q,2))
            api.advance(s,96,false);assert(s.active.status=="lost")
            assert(not api.close(s,"paid",119))
            assert(api.close(s,"paid",120) and not api.close(s,"paid",120))
            assert(api.accept(s,q,99));api.advance(s,96,true)
            assert(s.active.status=="delay")
            api.advance(s,100,false)
            local a=s.active
            assert(a.status=="ready" and api.storage(a,172)==0 and api.storage(a,173)>0)
            assert(api.reroute(a,180,"bar"))
            api.advance(s,228,false);assert(not api.reroute(a,229,"cordon"))
            assert(api.close(s,"issued",229) and not api.quote(s,x,env))
        """)

    def test_native_save_issue_error_and_replay(self):
        self.lua("""
            start()
            local t=o.offer("buy",x)
            assert(t and o.confirm(t) and not o.confirm(t))
            assert(info.cancel_new_orders_pri_mlr and not info.pri_special_trader_mlr_order_in_process)
            local before=c.cash("USD")
            assert(before==5000-t.n)
            h=48;local invoice=o.offer("issue")
            local d=save();send("load_state",d)
            assert(not o.confirm(invoice))
            invoice=o.offer("issue")
            fail=true;assert(not o.confirm(invoice) and items==0 and c.cash("USD")==before)
            fail=false;away=true;assert(not o.confirm(invoice));away=false
            assert(o.confirm(invoice) and last==t.q.sec and items==1 and not o.confirm(invoice))
            assert(c.cash("USD")==5000-t.q.total and not o.active())
            assert(o.preview(x)==nil and not info.cancel_new_orders_pri_mlr)
        """)

    def test_insurance_charged_once_and_paid_once(self):
        self.lua("""
            start();x.route="bar";x.insured=true
            local t=o.offer("buy",x);assert(o.confirm(t))
            local d=save();d.lz_special.active.roll=0;send("load_state",d)
            h=t.q.eta;assert(o.active().status=="lost" and not o.offer("claim"))
            h=h+24;local ticket=o.offer("claim")
            assert(o.confirm(ticket) and not o.confirm(ticket))
            assert(c.cash("USD")==5000-t.q.premium and items==0)
            assert(not info.cancel_new_orders_pri_mlr)
        """)

    def test_active_vanilla_order_currency_and_tamper(self):
        self.lua("""
            start()
            info.pri_special_trader_mlr_order_in_process=true
            assert(not o.offer("buy",x));info.pri_special_trader_mlr_order_in_process=nil
            local q=o.offer("buy",x)
            q.n=1;assert(not o.confirm(q))
            q=o.offer("buy",x);q.q.item=2;assert(not o.confirm(q))
            x.code="EUR";q=o.offer("buy",x);assert(not o.confirm(q))
            assert(c.cash("USD")==5000 and not o.active())
            map="zaton";x.source=2;x.code="ETH";x.budget=1
            q=o.offer("buy",x);assert(q.q.item~=x.item)
            surge_manager={is_started=function()return true end}
            assert(not o.confirm(q) and c.balance("ETH")==5000)
            surge_manager=nil;assert(o.confirm(q));assert(o.confirm(o.offer("cancel")))
            assert(c.balance("ETH")==5000-q.n+math.floor(q.q.deposit*.8))
        """)

    def test_pda_fields_and_repeated_confirmation(self):
        self.lua("""
            start()
            local ui=lz_special_pda
            local w={special=ui.new(),lines={}}
            function w:Refresh(msg)
                ui.draw(self,function(w,n,v)w.lines[n]=v end,noop,msg)
            end
            w:Refresh()
            ui.action(w,6);ui.action(w,8)
            assert(w.special.item==2)
            ui.action(w,10);assert(w.special.pending)
            ui.action(w,10);assert(o.active().item==2)
            h=48;ui.action(w,5);ui.action(w,10);ui.action(w,10)
            assert(items==1 and not o.active())
        """)
