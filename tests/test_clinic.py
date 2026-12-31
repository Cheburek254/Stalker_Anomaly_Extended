import unittest

import test_runtime


class Clinic(unittest.TestCase):
    def setUp(self):
        f = test_runtime.Runtime()
        f.setUp()
        self.run_lua = f.run_lua
        self.run_lua("""
            h,v,b=lz_health,lz_vitals,lz_base
            now=0
            lz_shelter.hour=function()return now/60 end
            lz_shelter.box=function()return 77 end
            here=1
            lz_home.here=function()return here end
            lz_home.get=function(i) if i==1 then return {owned=true} end end
            db.actor.cash=60000
            function make()
                assert(b.confirm(b.quote(1,1,1,"build")))
                assert(b.confirm(b.quote(1,1,3,"build")))
                assert(b.confirm(b.quote(1,1,1,"run")))
                assert(b.confirm(b.quote(1,1,nil,"herbs")))
                now=720
                assert(b.confirm(b.quote(1,1,3,"run")))
                now=1440
                assert(b.module_info(1,3).bin.meds==1)
            end
        """)

    def test_leg_trauma(self):
        self.run_lua("""
            t=h.new(0,1)
            assert(not h.impact(t,.9,2) and not h.impact(t,.21,3))
            assert(h.impact(t,.25,7) and t.ill.leg=='right' and h.drag(t)==24)
            assert(not h.impact(t,.8,4))
            h.consume(t,'medkit',0,0)
            assert(not t.ill.care)
            h.consume(t,'medkit_army',0,0)
            assert(t.ill.care and t.ill.finish==960)
            h.advance(t,60);h.consume(t,'survival_kit',0,0)
            assert(t.ill.finish==960 and h.treat(t,3))
            assert(t.ill.finish==420 and not h.treat(t,3))
            assert(h.doctor(t,0,4200) and t.ill.finish==120)
        """)

    def test_indoor_safety_and_callback(self):
        self.run_lua("""
            local t=v.state()
            t.seed=1
            for _,f in ipairs(hooks.actor_on_hit_callback) do f(db.actor,.5,nil,nil,4) end
            assert(not t.ill)
            here=nil
            for _,f in ipairs(hooks.actor_on_hit_callback) do f(db.actor,.5,nil,nil,4) end
            assert(t.ill and t.ill.leg=='left')
        """)

    def test_crafting_to_home_treatment(self):
        self.run_lua("""
            make()
            local t=v.state()
            assert(h.expose(t,'fracture',1))
            local q=v.home_offer()
            assert(q.stock==1 and q.minutes==600)
            here=2;assert(not v.home_pay(q))
            here=1
            local dump={}
            send('save_state',dump);send('load_state',dump)
            assert(not v.home_pay(q))
            local cash=db.actor.cash
            local w={vitals={},Refresh=noop}
            local p=lz_vitals_pda
            p.draw(w,noop,noop);p.action(w,7);p.draw(w,noop,noop)
            assert(w.vitals.pending)
            q=w.vitals.pending
            p.action(w,15)
            assert(v.state().ill.clinic and not v.home_pay(q) and not v.home_offer())
            assert(db.actor.cash==cash and b.module_info(1,3).bin.meds==0)
            now=2040;assert(not v.state().ill)
        """)

    def test_antirad_is_separate_and_redeem_invalidates_quote(self):
        self.run_lua("""
            make()
            local t=v.state()
            assert(h.expose(t,'fallout',1))
            assert(not v.home_offer())
            now=1500
            local q=v.home_offer()
            assert(q.stock==0 and q.item=='antirad' and not v.home_pay(q))
            t.ill.kind='wound'
            q=v.home_offer();assert(q.stock==1)
            alife_create=function()return true end
            assert(b.confirm(b.quote(1,3,nil,'redeem')))
            assert(not v.home_pay(q) and not v.state().ill.care)
        """)

    def test_shorter_recovery_never_extended(self):
        self.run_lua("""
            local t=h.new(0,1)
            assert(h.expose(t,'chill',1))
            h.advance(t,20)
            h.consume(t,'tea',0,.1)
            assert(not h.clinic(t,1) and not h.treat(t,2))
            assert(h.treat(t,3) and t.ill.finish==200)
        """)
