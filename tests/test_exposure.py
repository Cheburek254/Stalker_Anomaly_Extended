import unittest

import test_runtime


class Exposure(unittest.TestCase):
    def setUp(self):
        f = test_runtime.Runtime()
        f.setUp()
        self.run_lua = f.run_lua
        self.run_lua("""
            h,e=lz_health,lz_exposure
            t=h.new(0,1)
            function route(wet,mask,n,coat)
                for i=1,n do
                    h.advance(t,t.now+5)
                    e.sample(t,{wet=wet,dust=not wet,mask=mask,coat=coat or 0},5)
                end
            end
        """)

    def test_mask_dose_and_treatment(self):
        self.run_lua("""
            route(false,1,90);assert(not t.risk)
            route(false,0,23);assert(not t.ill)
            route(false,0,1);assert(t.ill.kind=='dust' and h.stage(t)=='latent')
            h.advance(t,t.now+60)
            e.sample(t,{safe=true,mask=1,coat=0},5)
            assert(not t.ill.care)
            route(true,1,10,1)
            assert(t.ill.care and h.drag(t)<5)
            assert(h.doctor(t,0,1300) and not h.doctor(t,0,1300))
        """)

    def test_weather_and_rest(self):
        self.run_lua("""
            route(true,0,15);assert(t.ill.kind=='chill')
            h.advance(t,t.now+20)
            h.consume(t,'tea',0,.1)
            assert(t.ill.care and t.ill.finish==t.now+240)
            t=h.new(0,1);t.rest=.2;t.rolls.chill=0
            route(true,0,30)
            assert(t.ill.kind=='airways')
            h.advance(t,t.now+180)
            h.sleep(t,5,false);assert(not t.ill.care)
            h.sleep(t,5,true);assert(t.ill.care and t.wet==0)
        """)

    def test_no_hazard_during_skipped_time_or_under_cover(self):
        self.run_lua("""
            local last={}
            level.rain_factor=function()return 1 end
            e.tick(t,last,db.actor,false)
            h.advance(t,480);e.tick(t,last,db.actor,false)
            assert(not t.wet)
            h.advance(t,484);e.tick(t,last,db.actor,false)
            assert(t.wet==4)
            level.name=function()return 'l02_garbage' end
            h.advance(t,488);e.tick(t,last,db.actor,false)
            assert(t.wet==4)
            GetEvent=function()return true end
            h.advance(t,490);e.tick(t,last,db.actor,false)
            assert(t.wet==0 and t.dose==0)
            GetEvent=nil;level.rain_factor=function()return 0 end
            db.actor.item_in_slot=function(_,slot)if slot==12 then
                return {section=function()return 'helm_m40' end,condition=function()return .8 end}
            end end
            local x=e.environment(db.actor,false)
            assert(x.mask==.8 and x.dust)
        """)

    def test_handling_and_clean_water(self):
        self.run_lua("""
            e.dirty(t);h.consume(t,'flask',0,.1);h.consume(t,'bread',.1,0)
            assert(not t.risk and not t.dirty)
            e.dirty(t);h.consume(t,'bread',.1,0)
            assert(t.ill.kind=='enteric')
            h.advance(t,120);h.consume(t,'mineral_water',0,.1)
            assert(t.ill.care and t.ill.finish==660)
        """)

    def test_saved_risk_and_page(self):
        self.run_lua("""
            lz_shelter.hour=function()return 0 end
            e.dirty(lz_vitals.state())
            local dump={}
            send('save_state',dump);send('load_state',dump)
            local w={vitals={},Refresh=noop}
            lz_vitals_pda.action(w,5)
            assert(w.vitals.exposure and lz_vitals.state().dirty==90)
            lz_vitals_pda.draw(w,noop,noop)
            lz_vitals_pda.action(w,5)
            assert(not w.vitals.exposure)
        """)
