import os
from pathlib import Path
import unittest
import test_front
import test_runtime
import health24


class Health(unittest.TestCase):
    def setUp(self):
        fixture=test_runtime.Runtime()
        fixture.setUp()
        self.vm=fixture.lua
        self.lua=fixture.run_lua
        self.lua("""
            h=lz_health; sk=lz_skills; v=lz_vitals; now=0
            lz_shelter.hour=function() return now/60 end
            t=v.state()
            function maxskill(k) t.training.xp[k]=600 end
            function near(a,b) assert(math.abs(a-b)<.00001,tostring(a).." != "..tostring(b)) end
            function event(name,...) for _,f in ipairs(hooks[name]) do f(...) end end
        """)

    def test_book_replay_midnight_and_cap(self):
        self.lua("""
            for i,k in ipairs(sk.order) do
                local b=sk.book()
                assert(#sk.effects(k,0)>0)
                if k~="charisma" then
                    assert(sk.earn(b,k,12,0,"a")==12 and sk.earn(b,k,5,0,"a")==0)
                    assert(sk.earn(b,k,1,0,"b")==0 and sk.earn(b,k,5,0,"c")==3)
                    assert(sk.earn(b,k,3,0,"d")==0 and sk.earn(b,k,12,1,"a")==12)
                    assert(sk.earn(b,k,18,0,"a")==0)
                    for day=2,45 do sk.earn(b,k,18,day,"a") end
                    assert(b.xp[k]==600 and sk.rank(b,k)==20)
                end
            end
            assert(h.learn(t,"charisma",8,"a")==0 and h.learn(t,"fake",2,"a")==0)
            h.walk(t,500,true,true,true)
            for i=1,55 do h.walk(t,10,true,true,false) end
            assert(t.training.xp.stealth==10 and t.training.xp.strength==2 and t.training.xp.endurance==2)
            save={};send("save_state",save)
            h.walk(t,10,true,true,false)
            send("load_state",save)
            assert(v.state().metres.endurance==0 and save.lz_vitals.training.xp.stealth==10)
        """)

    def test_safe_cooked_and_risk_gate(self):
        self.lua("""
            t=h.new(0,1)
            h.consume(t,"meat_boar_a",.3,0);h.consume(t,"meat_boar_b",.3,0)
            assert(t.count==0 and t.side==0 and not t.rolls.gut)
            h.consume(t,"mutant_part_boar_chop",.497,0)
            assert(h.stage(t)=="latent" and h.drag(t)==5)
            assert(not h.expose(t,"fallout",1))
            h.advance(t,89);assert(not h.fee(t,20))
            h.advance(t,90);assert(h.stage(t)=="signs" and h.fee(t,20)==1188)
            h.advance(t,570);assert(h.stage(t)=="acute" and h.drag(t)==15)
            local _,_,used=h.consume(t,"antirad",0,0);assert(not used)
            _,_,used=h.consume(t,"antiemetic",0,0)
            assert(used and t.ill.finish==930 and h.stage(t)=="recover")
            _,_,used=h.consume(t,"antiemetic",0,0);assert(not used)
            h.sleep(t,8,true)
            assert(t.ill.finish==810)
            h.advance(t,810);assert(not t.ill and not h.expose(t,"gut",1))
            h.advance(t,3690);assert(h.expose(t,"gut",1))
            assert(not h.advance(t,0))
            t=h.new(0,1234)
            assert(not h.expose(t,"gut",0) and not h.expose(t,"gut",1))
            h.advance(t,1440);assert(h.expose(t,"gut",1))
        """)

    @unittest.skipUnless(os.getenv('LZ_GAME'),'needs unpacked game')
    def test_raw_meat_recipes(self):
        import re
        path=next((Path(os.environ['LZ_GAME'])/'configs/items').rglob('items_monster.ltx'))
        source=path.read_text('cp1251',errors='replace')
        pairs=re.findall(r'^\[(\w+)\]:mutant_part_general_meat[^\[]+?cooking_result\s*=\s*(\w+)',source,re.M)
        self.assertEqual(len(pairs),10)
        risk=self.vm.globals().h.risky
        for raw,meal in pairs:
            self.assertTrue(risk(raw))
            for suffix in ('','_a','_b'):
                self.assertFalse(risk(meal+suffix))

    def test_diet_and_prevention(self):
        self.lua("""
            h.consume(t,"tea",0,.4)
            h.consume(t,"bread",.217,0)
            assert(h.balanced(t)==0)
            h.advance(t,120);h.consume(t,"meat_boar",.514,0)
            assert(h.balanced(t)==240 and h.exert(t,1)==.96)
            h.advance(t,360);assert(h.balanced(t)==0 and h.exert(t,1)==1)
            h.consume(t,"tetanus",0,0)
            h.trauma(t,true);t.seed=1;h.advance(t,480)
            assert(not t.ill and not t.rolls.wound)
        """)

    def test_injury_and_recovery(self):
        self.lua("""
            h.trauma(t,true)
            h.advance(t,119);h.consume(t,"bandage",0,0)
            h.advance(t,120);assert(not t.open and not t.rolls.wound)
            h.trauma(t,true);t.seed=1;h.advance(t,240)
            assert(t.ill.kind=="wound")
            h.advance(t,480);h.consume(t,"bandage",0,0)
            assert(not t.ill.care)
            h.consume(t,"antibio_sulfad",0,0)
            assert(t.ill.finish==1080)
            t=h.new(0,1)
            for n=0,3 do h.advance(t,n*60);h.observe(t,.2,.1,.1,.8,.6,0,true) end
            assert(not t.ill)
            for n=4,7 do h.advance(t,n*60);h.observe(t,.2,.1,.1,.8,0,0,false) end
            assert(t.ill.kind=="fatigue")
            h.advance(t,450);h.sleep(t,4,false);assert(not t.ill.care)
            h.sleep(t,6,false);assert(t.ill.care and t.ill.finish==570)
            t=h.new(0,1)
            h.observe(t,1,1,1,1,.4,0,false);h.advance(t,60);h.observe(t,1,1,1,1,.4,0,false)
            assert(t.ill.kind=="fallout")
            h.advance(t,120);h.consume(t,"antirad",0,0);assert(t.ill.finish==480)
        """)

    def test_doctor_revalidates_location_funds_replay_and_save(self):
        self.lua("""
            level.name=function()return "l05_bar" end
            function get_story_object(id) if id=="bar_dolg_medic" then return npc end end
            assert(h.expose(t,"wound",1))
            now=242
            q=v.offer();assert(q and q.price==2800)
            assert(not v.pay(q))
            db.actor.cash=5400
            distance=5;assert(not v.pay(q));distance=4
            save={};send("save_state",save);send("load_state",save)
            assert(not v.pay(q))
            q=v.offer(); now=250;assert(not v.pay(q))
            q=v.offer();q.price=1;assert(not v.pay(q))
            q=v.offer()
            local debit=db.actor.give_money
            db.actor.give_money=noop
            assert(not v.pay(q));db.actor.give_money=debit
            assert(v.pay(q) and not v.pay(q) and not v.offer())
            assert(db.actor.cash==2600)
            save={};send("save_state",save);send("load_state",save)
            now=309;assert(h.stage(v.state())=="recover")
            now=310;assert(h.stage(v.state())=="well")
        """)

    def test_percentages_and_animation_guards(self):
        self.lua("""
            for _,k in ipairs(sk.order) do maxskill(k) end
            near(h.exert(t,.6,"jump"),.6*.9/1.15)
            near(h.exert(t,.6,"aim"),.6/1.15/1.2)
            near(h.exert(t,.6,"melee"),.6*.92/1.15)
            h.observe(t,.2,.2,.2,.8,0,0,false)
            local f,w=h.consume(t,"bread",.3,.4);near(f,.036);near(w,.048)
            near(h.sleep(t,8,true),.056)
            local a={anm_name="anm_reload",anm_speed=1}
            event("actor_on_weapon_jammed",npc)
            event("actor_on_hud_animation_play",a,npc)
            near(a.anm_speed,1/.9)
            local b={ret_value=12};event("actor_on_missile_throw_force",nil,12,b)
            near(b.ret_value^2,144*1.06)
            local p=lz_physio_hooks.retime({[0]="a",[1]="b",[378]="c",[379]="d",[380]="e",[4150]="x"},.9)
            assert(p[0]=="a" and p[1]=="b" and p[340]=="c" and p[341]=="d" and p[342]=="e" and p[3735]=="x")
            for n=1,9 do assert(not h.spare(t,"kit")) end
            assert(h.spare(t,"kit") and not h.spare(t,"other"))
        """)

    def test_native_sampling_and_no_compounding(self):
        self.lua("""
            local a=db.actor
            local last_drink,last_sleep=5000,8000
            actor_status_thirst={get_water_deprivation=function() return last_drink/10000 end}
            actor_status_sleep={get_sleep_deprivation=function() return last_sleep/10000 end}
            lz_home.here=noop
            a.power,a.food,a.bleeding,a.radiation=.8,.5,0,0
            function a:cast_Actor() return self end
            function a:conditions() return self end
            function a:GetSatiety() return self.food end
            function a:change_satiety(v) self.food=self.food+v end
            function a:change_power(v) self.power=self.power+v end
            function a:position() return {distance_to=function()return 4 end} end
            function a:get_total_weight() return 30 end
            function IsMoveState() return false end
            for k,value in pairs({max_weight=40,max_walk_weight=58,crouch_coef=.5,damage_stagger_time_factor=1}) do
                a["get_actor_"..k]=function()return value end
                a["set_actor_"..k]=function(o,n)value=n end
            end
            ini_sys={r_float_ex=function(o,s,k) return k=="eat_satiety" and .2 or -4 end}
            for _,k in ipairs(sk.order) do maxskill(k) end
            local ms=0
            time_global=function()ms=ms+1000;return ms end
            level.present=function()return true end
            local update=hooks.actor_on_update[#hooks.actor_on_update]
            update()
            near(a:get_actor_max_weight(),43.2);near(a:get_actor_max_walk_weight(),62)
            a.food=.4;last_drink=6000;update()
            near(a.food,.405);near(last_drink,5950)
            event("actor_on_item_use",nil,"bread")
            event("actor_on_sleep",8);update()
            near(last_drink,5470);near(last_sleep,7440);near(a.food,.429)
            update();near(last_drink,5470);near(a:get_actor_crouch_coef(),.525)
            near(a:get_actor_max_weight(),43.2);near(a:get_actor_damage_stagger_time_factor(),.88)
        """)

    def test_pda_all_pages(self):
        self.lua("""
            local x={vitals={}}
            local lines={}
            local function line(w,n,v) lines[n]=v end
            function x:Refresh() lz_vitals_pda.draw(self,line,noop) end
            local act=lz_vitals_pda.action
            x:Refresh();act(x,4)
            for i=1,16 do
                assert(x.vitals.index==i and lines[10] and lines[6])
                act(x,2)
            end
            assert(x.vitals.index==1);act(x,4);assert(not x.vitals.index)
        """)
        self.assertEqual(len(list(health24.guide())),16)

    @unittest.skipUnless(os.getenv('LZ_GAME'),'needs unpacked game')
    def test_real_vanilla_guide_queue_repair_and_thirst(self):
        root=Path(os.environ['LZ_GAME'])/'scripts'
        def script(k):return (root/(k+'.script')).read_text('cp1251',errors='replace')
        self.lua("""
            clsid={smart_terrain=1}
            function alife()return {object=function()return {position={},clsid=function() return 1 end,
                name=function()return "zat_stalker_base_smart" end}end} end
            function db.actor:position()return {distance_to=function()return 80 end}end
            function strformat(k,v)return v end
            function c.charm() return 20,600 end
            dialogs={break_dialog=noop,relocate_money_from_actor=function(a,b,n)bill=n end}
            ka_travel=setmetatable({},{__index=_G})
        """)
        self.vm.eval('function(s)setfenv(assert(loadstring(s)),ka_travel)() end')(script('ka_travel'))
        src=script('actor_effects')
        fx=src[src.index('function play_item_fx(name)'):src.index('function play_continuous_effect(')]
        src=script('item_repair')
        repair=src[src.index('function UIRepair:OnRepair()'):src.index('function UIRepair:OnKeyboard(')]
        src=script('actor_status_thirst')
        drink=src[src.index('function get_water_deprivation('):].split('\nend',1)[0]+'\nend'
        self.lua("""
            function normalize(v) return v/10000 end
            function clamp(v) return v end
            local last_drink=4200
        """+drink+"""
            lz_physio_hooks.refund(get_water_deprivation,"last_drink",.1)
            near(get_water_deprivation(),.32)
            local item_in_use={}
            local opt={enable_animations=true}
            local time_disabled,animation_start=0,true
            time_global=function()return 100 end
            ini_eff={section_exist=function()return true end,line_count=function()return 1 end,
                r_line_ex=function()return true,4150,"free" end}
        """+fx+"""
            actor_effects={play_item_fx=play_item_fx}
            local degrade_factor=.2
            UIRepair={}
        """+repair+"""
            item_repair={UIRepair=UIRepair}
            utils_item={discharge=noop,degrade=function(o,v)wear=v end}
            game_statistics={increment_statistic=noop}
            function IsItem()return false end
            function npc:set_condition(n)self.n=n end
            local w={CC={{GetCell_Selected=function()return npc end},{GetCell_Selected=noop}},
                con_val={[4]=90},obj=item,OnCancel=noop}
            maxskill("aid");maxskill("maintenance")
            lz_physio_hooks.install();lz_physio_hooks.install()
            assert(ka_travel.text_travel_to_zaton()==760)
            pcall(ka_travel.travel_to_zaton)
            assert(bill==760)
            actor_effects.play_item_fx("bandage")
            assert(item_in_use["100"][3735]=="free")
            UIRepair.OnRepair(w);near(wear,.18);near(npc.n,.9)
        """)

    def test_production_credit_does_not_change_on_preview(self):
        f=test_front.Front()
        f.setUp()
        f.depot()
        f.lua("""
            a.ranks={craft=20,management=20,logistics=20}
            local m=lz_modules
            assert(m.run(s,1,1,"build"))
            assert(m.info(s,1,1).hours==11 and not a.credit_craft)
            assert(m.run(s,1,1,"run") and a.credit_craft==4400)
            step(11);assert(b.water==1 and a.completed==1)
            local q=d.freight(s,home,dest,"water",1,true)
            assert(q.eta==32 and not a.credit_logistics)
            assert(cmd("ship",{from=home,to=dest,item="water",n=1,insured=true}))
            assert(a.credit_logistics==6000)
            local w=e.home
            w.wear=6
            local initial=u.cash
            assert(cmd("service_order") and u.cash==initial-774)
            w.power=5;w.saved=180;b.raw=4
            assert(cmd("batch","ammo") and w.power==5 and w.saved==0)
            assert(w.job.eta==22)
        """)

    def test_stealth_applies_only_to_crouching_player_and_selected_sounds(self):
        self.lua("""
            maxskill("stealth")
            snd_type={monster_step=1,item_drop=2,item_use=3,item_pick_up=4,weapon_reload=5,weapon_shoot=6}
            function db.actor:id() return 1 end
            function IsMoveState() return crouch end
            xr_hear={hear_callback=function(_,_,_,_,power)return power end}
            lz_physio_hooks.install()
            local function heard(id,kind) return xr_hear.hear_callback(nil,id,kind,nil,100) end
            assert(heard(1,1)==100)
            crouch=true
            assert(heard(1,1)==85 and heard(1,2)==90 and heard(1,6)==100 and heard(2,1)==100)
            local f={volume_mult=.5}
            event("on_before_play_hud_sound","sndReload",db.actor,f)
            near(f.volume_mult,.45)
            event("on_before_play_hud_sound","sndShot",db.actor,f)
            near(f.volume_mult,.45)
        """)

    def test_carcass_and_report_receipts(self):
        self.lua("""
            ui_mutant_loot={UIMutantLoot={Loot=function(w,ok)
                if ok then w.loot.fang.count=w.loot.fang.count-1 end
            end}}
            lz_physio_hooks.install()
            local w={id=4,loot={fang={count=2}}}
            local loot=ui_mutant_loot.UIMutantLoot.Loot
            loot(w,false);assert(not t.training.xp.harvest)
            loot(w,true);loot(w,true);assert(t.training.xp.harvest==4)
        """)
        f=test_front.Front()
        f.setUp()
        f.lua("""
            trainer=lz_skills.book()
            trainer.xp.intel=600
            lz_vitals={scale=function(k,key,v)return lz_skills.value(k,key,lz_skills.rank(trainer,k),v) end,
                earn=function(k,n,id) return lz_skills.earn(trainer,k,n,0,id) end}
        """)
        f.field()
        f.lua("""
            local view=p.field_info(gate)
            assert(view.ttl==22 and trainer.xp.perception==3)
            assert(not p.order(gate,"report",view))
            for hr=2,20 do now=hr;hooks.squad_on_update(q) end
            assert(p.field_info(gate).rally)
            for hr=21,23 do now=hr;hooks.squad_on_update(q) end
            assert(not p.field_info(gate).rally)
        """)

    def test_scenario_reproducibility(self):
        runs=list(health24.trials(4))
        self.assertEqual(runs,list(health24.trials(4)))
        for r in runs:
            self.assertEqual(r['jobs'],r['pace']*42)
            self.assertEqual(r['total'],sum(r[k] for k in ('gut','wound','fallout','fatigue')))
            self.assertLessEqual(r['hours'],1008)
            if r['mode']=='risk':
                self.assertEqual(r['fee'],0)
