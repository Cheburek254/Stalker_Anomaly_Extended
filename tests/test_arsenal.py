from pathlib import Path
import os
import re
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import build_ammo as build
import scenarios
import payload
import fittings as ft
import fitting_lab
import struct
import tempfile


class Arsenal(unittest.TestCase):
    def setUp(self):
        self.lua=scenarios.engine('lz_fittings','lz_fit_visual','lz_bench','lz_ammo','lz_clean_ammo',
                                  'lz_core','lz_builds','lz_fit_light','lz_armory').execute
        self.lua("""
            function noop() end
            db={actor={id=function() return 0 end,level_vertex_id=noop,game_vertex_id=noop,
                position=function() return {distance_to=function() return distance end} end}}
            objs={}
            function item(k,id)
                local obj={section=function() return k end,id=function() return id end,
                    parent=function() return db.actor end,position=noop,ammo_get_count=function() return 3 end}
                objs[id]=obj
                return obj
            end
            function alife_object(id) return objs[id] end
            level={object_by_id=alife_object}
            function alife_release(o)
                if fail==o then return false end
                objs[o:id()]=nil
                return true
            end
            function IsItem(t,k) return t=="ammo" and k:sub(1,5)=="ammo_" end
            ini_sys={section_exist=function(_,sec) return sec~="ammo_missing" end,
                r_u32=function() return 15 end}
            actor_menu={set_msg=noop}
            game={translate_string=tostring}
            DIK_keys={DIK_HOME=1,DIK_END=2,DIK_INSERT=3,DIK_PRIOR=4,DIK_NEXT=5}
            ui_events={WINDOW_KEY_RELEASED=7}
            EDDListType={iActorBag=3}
            ui_inventory={UIInventory={OnKeyboard=noop}}
            st={player_created_stashes={[1]="ruck"}}
            storage={}
            alife_storage_manager={get_state=function() return st end}
            function se_save_var(id,_,k,v) storage[id..k]=v end
            function se_load_var(id,_,k) return storage[id..k] end
            function IsWeapon(obj) return obj==gun end
            distance=3
            bag=item("inv_backpack",1)
            gun=item("wpn_ak74_1p29",2)
            stat={ZoomCamDispersion=1,CamDispersion=1,CamDispersionInc=1,CamMaxAngleHorz=1}
            for _,k in ipairs({"ZoomCamDispersion","CamDispersion","CamDispersionInc","CamMaxAngleHorz"}) do
                stat["Get"..k]=function() return stat[k] end
                stat["Set"..k]=function(_,v) stat[k]=v end
            end
            function gun:cast_Weapon() return stat end
            b=lz_bench
            kit=item("lz_ak_cover",3)
            c=lz_clean_ammo
            m=lz_builds
            core=lz_core
            hooks={}
            function RegisterScriptCallback(name,callback) hooks[name]=callback end
            printf=noop
            core.on_game_start()
            day=5
            region="l01_escape"
            function lz_wallet.get_day() return day end
            level.name=function() return region end
            level.present=function() return true end
            function db.actor:alive() return true end
            function db.actor:iterate_inventory(f)
                for id,o in pairs(objs) do if id>1 and o:parent()==self then f(nil,o) end end
            end
            created=0
            function alife_create(k,actor,inside)
                assert(actor==db.actor and inside)
                if refuse==k then return nil end
                created=created+1
                return item(k,500+created)
            end
            function deposit(n)
                local s=core.journal()
                s.lots.RUB=n
                hooks.load_state({living_zone=s})
            end
        """)

    def test_device_rail_and_atomic_preset(self):
        self.lua("""
            local front=item("lz_ak_front",4)
            local lamp=item("lz_ak_lamp",5)
            local dot=item("lz_ak_dot",6)
            assert(not b.drag(lamp,gun,3,3) and objs[5])
            assert(not b.drag(front,gun,3,3) and objs[4])
            assert(b.bind(bag) and b.drag(front,gun,3,3))
            distance=25
            assert(b.drag(lamp,gun,3,3))
            local a=b.current(gun)
            assert(m.save(gun,1,a))
            a.device=nil
            assert(b.drag(dot,gun,3,3))
            assert(m.save(gun,2,b.current(gun)))
            assert(m.load(gun,1).device=="lz_ak_lamp")
            assert(m.load(gun,2).device=="lz_ak_dot")
            assert(not b.configure(gun,{device="lz_ak_lamp"}))
            assert(not b.configure(gun,{}))
            assert(b.configure(gun,m.load(gun,1)))
            assert(b.current(gun).device=="lz_ak_lamp")
            distance=2
            assert(not b.remove(gun,"lz_ak_front"))
            assert(b.configure(gun,{}) and stat.CamMaxAngleHorz==1)
            assert(b.remove(gun,"lz_ak_front") and created==1)
            assert(not b.remove(gun,"lz_ak_front") and created==1)
            assert(not b.configure(gun,m.load(gun,1)))
            assert(not m.save(gun,3,{}))
            gun=item("wpn_pm",9)
            assert(not m.load(gun,1) and not m.save(gun,1,a))
        """)

    def test_order_and_partial_delivery(self):
        self.lua("""
            assert(b.bind(bag))
            deposit(50000)
            local plan={top="lz_ak_cover",rear="lz_ak_stock",hold="lz_ak_grip"}
            local q=m.quote(gun,plan)
            assert(q.status.lz_ak_cover=="bag" and #q.missing==2)
            assert(q.grams==490 and q.subtotal==q.full-q.prices.lz_ak_cover)
            assert(q.total==q.subtotal+math.ceil(q.subtotal*0.15))
            assert(core.order_fittings(q,gun,plan))
            assert(not core.order_fittings(q,gun,plan))
            assert(core.balance("RUB")==50000-q.total and core.journal().spent==q.total)
            assert(#core.journal().receipts==1 and not core.collect_fittings())
            assert(core.journal().receipts[1].fee==q.fee)
            day=q.due
            distance=55
            assert(not core.collect_fittings() and created==0)
            distance=2
            refuse="lz_ak_grip"
            assert(not core.collect_fittings() and created==1)
            local tmp={}
            hooks.save_state(tmp)
            hooks.load_state(tmp)
            assert(#core.delivery().queue==1)
            refuse=nil
            assert(core.collect_fittings() and created==2)
            assert(not core.collect_fittings() and created==2)
            assert(m.quote(gun,plan).total==0)
            assert(m.install(gun,plan,"top"))
            assert(m.quote(gun,plan).status.lz_ak_cover=="active")
            assert(not core.order_fittings(q,gun,plan))
        """)

    def test_order_validation(self):
        self.lua("""
            local plan={hold="lz_ak_grip"}
            assert(not core.order_fittings(m.quote(gun,plan),gun,plan))
            deposit(50000)
            region="l04u_labx18"
            local ok,reason=core.order_fittings(m.quote(gun,plan),gun,plan)
            assert(not ok and reason=="offline")
            region="l01_escape"
            local q=m.quote(gun,plan)
            q.total=1
            assert(not core.order_fittings(q,gun,plan))
            q=m.quote(gun,plan)
            day=day+1
            assert(not core.order_fittings(q,gun,plan))
            q=m.quote(gun,plan)
            item("lz_ak_grip",4)
            assert(not core.order_fittings(q,gun,plan))
            assert(core.balance("RUB")==50000 and not core.delivery())
        """)

    def test_trophy_and_failed_detach(self):
        self.lua("""
            local npc={id=function() return 1 end,iterate_inventory=function(_,f) f(nil,gun) end}
            gun=item("wpn_ak74",4)
            function gun:cast_Weapon() return stat end
            function gun:parent() return npc end
            b.trophies(npc)
            assert(b.current(gun).hold=="lz_ak_grip")
            function gun:parent() return db.actor end
            b.restore(gun)
            assert(stat.CamDispersionInc==0.92)
            refuse="lz_ak_grip"
            assert(not b.remove(gun,refuse) and stat.CamDispersionInc==0.92)
            refuse=nil
            assert(b.remove(gun,"lz_ak_grip") and created==1 and stat.CamDispersionInc==1)
            assert(not b.remove(gun,"lz_ak_grip"))
            function gun:parent() return npc end
            b.trophies(npc)
            assert(not b.current(gun).hold)
        """)

    def test_active_lighting(self):
        self.lua("""
            assert(b.bind(bag) and b.drag(item("lz_ak_front",4),gun,3,3))
            assert(b.drag(item("lz_ak_lamp",5),gun,3,3))
            local hit=3
            level.get_target_dist=function() return hit end
            device=function() return {} end
            GetARGB=function(a,r,g,b) return g end
            vector=function() return {mad=function(v,a,d,n) v.offset=n end} end
            local obj=gun
            db.actor.active_item=function() return obj end
            local source={set_direction=noop,update=noop,set_position=function(l,v) l.offset=v.offset end}
            script_light=function() return source end
            local tick=lz_fit_light.tick
            tick()
            assert(source.enabled and source.range==6)
            assert(b.drag(item("lz_ak_dot",6),gun,3,3))
            tick()
            assert(source.enabled and source.range<0.1 and source.offset<hit)
            hit=100
            tick()
            assert(not source.enabled)
            hit=3
            tick()
            obj=nil
            tick()
            assert(not source.enabled)
        """)

    def test_preset_rollback_after_second_setter_fails(self):
        self.lua("""
            assert(b.bind(bag))
            assert(b.drag(kit,gun,3,3))
            assert(b.drag(item("lz_ak_stock",4),gun,3,3))
            assert(b.configure(gun,{}))
            stat.SetCamDispersion=nil
            assert(not b.configure(gun,{top="lz_ak_cover",rear="lz_ak_stock"}))
            assert(next(b.current(gun))==nil and stat.ZoomCamDispersion==1)
            assert(not b.remove(gun,nil))
            assert(not m.install(gun,nil,"rear"))
        """)

    def test_tab_layout_and_missing_weapon(self):
        self.lua("""
            local w={SetWndPos=noop,SetWndSize=noop,SetTextColor=noop,SetText=noop,Show=noop}
            w.TextControl=function() return w end
            function vector2() return {set=noop} end
            Frect=vector2
            function CScriptXmlInit()
                local function init() return w end
                return {ParseFile=noop,InitFrame=init,Init3tButton=init,InitTextWnd=init}
            end
            utils_ui={get_utils_xml=CScriptXmlInit}
            ui_item={get_sec_name=tostring}
            super=noop
            GetARGB=noop
            local ui=setmetatable({SetWndRect=noop,Register=noop,AddCallback=noop},{__index=UILZArmory})
            ui:__init()
            ui:Select(0)
            ui:Refresh()
            assert(ui.id==2 and #ui.rows==15 and #ui.actions==15)
            objs[2]=nil
            ui:Select(0)
            ui:Refresh()
            assert(not ui.id and not ui.pending)
        """)

    def test_tab_confirm_cancel_and_closed_window(self):
        self.lua("""
            deposit(50000)
            local tabid="tab"
            pda_dynamic_tabs={register=function(caption,fn)
                assert(caption=="st_lz_armory")
                return tabid
            end}
            ActorMenu={get_pda_menu=function() return {GetActiveSection=function() return tabid end} end}
            lz_armory.on_game_start()
            ui_item={get_sec_name=tostring}
            GetARGB=noop
            local ui=setmetatable({rows={},buttons={},bank=1},{__index=UILZArmory})
            for i=1,15 do
                ui.rows[i]={SetTextColor=noop,SetText=function(self,s) self.value=s end}
                ui.buttons[i]={Show=function(self,v) self.visible=v end,TextControl=function() return ui.rows[i] end}
            end
            ui:Select(0)
            ui:Refresh()
            ui:Action(6)
            ui:Action(7)
            assert(ui.plan.rear=="lz_ak_stock")
            ui:Action(4)
            ui:Action(11)
            ui:Action(5)
            assert(ui.plan.rear=="lz_ak_stock")
            ui:Action(12)
            assert(ui.pending and ui.buttons[15].visible)
            ui:Action(14)
            assert(not ui.pending and core.balance("RUB")==50000)
            ui:Action(12)
            tabid="other"
            ui:Action(15)
            assert(not core.delivery())
            tabid="tab"
            ui:Action(15)
            assert(core.delivery() and core.balance("RUB")<50000)
            ui:Action(15)
            assert(#core.journal().receipts==1)
        """)

    def test_market_categories(self):
        self.lua("""
            for _,loc in ipairs({"l01_escape","l08_yantar","l05_bar"}) do
                local price=lz_market.regional
                assert(price(loc,7,"ammo_lz_545_bs")==price(loc,7,"ammo_5.45x39_fmj"))
                assert(price(loc,3,"lz_ak_grip")==price(loc,3,"prt_i_ammo"))
                assert(price(loc,3,"lz_fit_pistol_rail")==price(loc,3,"prt_i_ammo"))
            end
        """)

    def test_complete_roster(self):
        counts=self.lua("""
            assert(b.bind(bag))
            local total,installs=0,0
            for sec,group in pairs(lz_fittings.groups) do
                total=total+1
                gun=item(sec,100+total)
                local props={}
                local w={}
                function gun:cast_Weapon() return w end
                function gun:weight() return props.weight or 1 end
                function gun:set_weight(x) props.weight=x end
                local function fit(k)
                    local spec=lz_fittings.parts[k]
                    local name=spec.stat
                    w["Get"..name]=function() return props[name] or 1 end
                    w["Set"..name]=function(_,x) props[name]=x end
                    assert(b.drag(item(k,8),gun,3,3) and not objs[8],sec.." "..k)
                    if spec.slot=="device" then assert(b.current(gun).device==k)
                    else assert(props[name]==spec.factor,k) end
                    installs=installs+1
                end
                for _,slot in ipairs({"top","rear","hold","side","front","device"}) do
                    for _,key in ipairs(lz_fittings.slots[group][slot] or {}) do fit(key) end
                end
                b.restore(gun)
                b.restore(gun)
                for k,v in pairs(se_load_var(gun:id(),nil,"lz_fittings")) do
                    local part=lz_fittings.parts[k]
                    if part.slot~="device" then assert(props[part.stat]==(v.active and part.factor or 1)) end
                end
                for _,slot in ipairs({"device","front","side","top","rear","hold"}) do
                    if lz_fittings.slots[group][slot] then assert(b.cycle(gun,slot)) end
                end
                for _,v in pairs(props) do assert(v==1) end
            end
            return total,installs
        """)
        self.assertEqual(counts,(543,531*5+12+521*3))

    def test_exclusive_mount_and_dependency(self):
        self.lua("""
            assert(b.bind(bag))
            stat.GetCamMaxAngleVert=function() return stat.v or 1 end
            stat.SetCamMaxAngleVert=function(_,v) stat.v=v end
            stat.GetCamStepAngleHorz=function() return stat.h or 1 end
            stat.SetCamStepAngleHorz=function(_,v) stat.h=v end
            local rail=item("lz_ak_rail",4)
            local side=item("lz_ak_balance",5)
            assert(not b.drag(side,gun,3,3) and objs[5])
            assert(b.drag(kit,gun,3,3))
            fail=rail
            assert(not b.drag(rail,gun,3,3) and objs[4])
            assert(stat.v==1 and stat.ZoomCamDispersion==0.93)
            fail=nil
            assert(b.drag(rail,gun,3,3))
            assert(stat.v==0.94 and stat.ZoomCamDispersion==1)
            distance=25
            assert(b.drag(side,gun,3,3) and stat.h==0.92)
            distance=1
            assert(not b.cycle(gun,"top") and not b.change(gun,"lz_ak_cover"))
            assert(b.cycle(gun,"side") and stat.h==1)
            assert(b.cycle(gun,"top") and stat.v==1)
            assert(b.cycle(gun,"top") and stat.ZoomCamDispersion==0.93)
            assert(b.cycle(gun,"top") and stat.ZoomCamDispersion==1 and stat.v==0.94)
        """)

    def test_no_cross_fit_or_unknown_prefix(self):
        self.lua("""
            assert(b.bind(bag))
            assert(not b.drag(item("lz_fit_ar_cover",4),gun,3,3) and objs[4])
            gun=item("wpn_ak74_unknown",5)
            assert(not b.compatible(gun))
            assert(not b.drag(kit,gun,3,3) and objs[3])
            gun=item("mounted_weapon",6)
            assert(not b.compatible(gun))
        """)

    def test_visual_pair_and_recovery(self):
        self.lua("""
            local names={"lz_default_rear","lz_ak_stock"}
            local shown={[false]={true,false},[true]={true,false}}
            local state={lz_ak_stock={active=true}}
            local enabled,missing,broken,active=false,false,false,gun
            ini_sys.r_bool_ex=function(_,_,flag) return enabled and flag=="lz_visual_rear" end
            db.actor.active_item=function() return active end
            function gun:get_bone_id(name,hud)
                if missing and name==names[2] then return 65535 end
                return name==names[1] and 1 or 2
            end
            function gun:bone_name(id) return names[id] end
            function gun:bone_visible(id,hud) return shown[hud][id] end
            function gun:set_bone_visible(id,v,recursive,hud)
                assert(not recursive)
                if broken and id==2 then error("absent") end
                shown[hud][id]=v
            end
            local function check(hud,on)
                assert(shown[hud][1]==not on and shown[hud][2]==on)
            end
            lz_fit_visual.sync(gun,state)
            check(true,false);check(false,false)
            enabled=true;missing=true
            lz_fit_visual.sync(gun,state)
            check(true,false);check(false,false)
            missing=false;broken=true
            lz_fit_visual.sync(gun,state)
            check(true,false);check(false,false)
            broken=false;active=nil
            lz_fit_visual.sync(gun,state)
            check(true,false);check(false,true)
            active=gun
            lz_fit_visual.sync(gun,state)
            check(true,true);check(false,true)
            lz_fit_visual.sync(gun,{})
            check(true,false);check(false,false)
        """)

    def test_skeleton_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test.ogf'
            blob=struct.pack('<I',1)+b'lz_default_rear\0wpn_body\0'+bytes(60)
            p.write_bytes(struct.pack('<II',13,len(blob))+blob)
            self.assertEqual(fitting_lab.bones(p),['lz_default_rear'])
            p.write_bytes(p.read_bytes()[:-1])
            with self.assertRaises(ValueError):fitting_lab.bones(p)

    def test_vertex_influences(self):
        def chunk(idx,data):
            return struct.pack('<II',idx,len(data))+data
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test.ogf'
            def mesh(kind,fmt,*args):
                vertex=struct.pack('<II',kind,1)+struct.pack(fmt,*args)
                p.write_bytes(chunk(9,chunk(0,chunk(3,vertex))))
            mesh(0x12071980,'<56xI',7)
            self.assertEqual(fitting_lab.weighted_vertices(p,7),1)
            self.assertEqual(fitting_lab.weighted_vertices(p,0),0)
            mesh(2,'<2H48xf8x',3,4,0)
            self.assertEqual(fitting_lab.weighted_vertices(p,4),0)
            self.assertEqual(fitting_lab.weighted_vertices(p,3),1)
            mesh(3,'<3H48x2f8x',1,2,3,0.25,0.5)
            self.assertEqual(fitting_lab.weighted_vertices(p,3),1)
            mesh(101,'<I',1)
            self.assertIsNone(fitting_lab.weighted_vertices(p,1))

    @unittest.skipUnless(os.getenv('LZ_MESHES') and os.getenv('LZ_GAME'),'local stock meshes')
    def test_model_pairs(self):
        data=fitting_lab.inspect(Path(os.environ['LZ_GAME']),Path(os.environ['LZ_MESHES']))
        self.assertEqual(len(data['models']),989)
        self.assertTrue(all(data['models'].values()))
        self.assertFalse(any(r['ready'] for r in data['rows']))
        rows={r['sec']:r for r in data['rows']}
        self.assertEqual(len(rows),543)
        self.assertEqual(data['weights'][rows['wpn_mp153']['world']],1732)
        for side in ('hud','world'):
            self.assertEqual(data['weights'][rows['wpn_ak74'][side]],0)
        self.assertNotIn('/*DATA*/',fitting_lab.render(data))

    def test_base_permissions_and_kit(self):
        self.lua("""
            assert(not b.bind(item("inv_backpack",4)))
            assert(not b.drag(kit,gun,3,3) and objs[3])
            assert(b.bind(bag))
            distance=4.01
            assert(not b.drag(kit,gun,3,3) and objs[3])
            distance=4
            assert(not b.drag(kit,gun,1,3) and objs[3])
            assert(b.drag(kit,gun,3,3) and not objs[3] and stat.ZoomCamDispersion==0.93)
            assert(not b.drag(item("lz_ak_cover",4),gun,3,3) and objs[4])
            b.removed({stash_id=1})
            assert(not b.at_base() and not b.change(gun,"lz_ak_cover"))
        """)

    def test_field_and_no_compounding(self):
        self.lua("""
            assert(not b.change(gun,"lz_ak_grip"))
            assert(b.drag(item("lz_ak_grip",5),gun,3,3))
            for _=1,12 do b.restore(gun) end
            assert(stat.CamDispersionInc==0.92)
            stat.CamDispersionInc=2
            b.restore(gun)
            assert(stat.CamDispersionInc==2*0.92)
            assert(b.change(gun,"lz_ak_grip") and stat.CamDispersionInc==2 and not objs[5])
            assert(b.change(gun,"lz_ak_grip") and stat.CamDispersionInc==2*0.92)
        """)

    def test_rollback(self):
        self.lua("""
            assert(b.bind(bag))
            fail=kit
            assert(not b.drag(kit,gun,3,3) and objs[3] and stat.ZoomCamDispersion==1)
            assert(not se_load_var(2,nil,"lz_fittings"))
            fail=nil
            stat.SetZoomCamDispersion=nil
            assert(not b.drag(kit,gun,3,3) and objs[3])
            assert(not b.drag(kit,item("wpn_pm",8),3,3) and objs[3])
        """)

    def test_inventory_keys(self):
        self.lua("""
            b.install()
            b.install()
            local keyboard=ui_inventory.UIInventory.OnKeyboard
            assert(keyboard({mode="loot",GetPartner=function() return bag end},1,7))
            assert(b.drag(item("lz_ak_stock",4),gun,3,3) and stat.CamDispersion==0.9)
            local ui={mode="inventory",CC={actor_bag={GetCell_Focused=function() return 1,1,gun end}}}
            assert(keyboard(ui,2,7) and stat.CamDispersion==1)
            assert(keyboard(ui,2,7) and stat.CamDispersion==0.9)
        """)

    def test_normalize_spawn(self):
        self.lua("""
            itms_manager={create_item=function(s,_,p) return s,p.ammo end}
            alife_create=function(s) return s end
            RegisterScriptCallback=noop
            c.on_game_start()
            c.on_game_start()
            local sec,n=itms_manager.create_item("ammo_5.45x39_fmj_verybad",nil,{ammo=7})
            assert(sec=="ammo_5.45x39_fmj" and n==7)
            assert(alife_create("ammo_m209_bad")=="ammo_m209")
            assert(c.clean("tool_bad")=="tool_bad" and c.clean("ammo_missing_bad")=="ammo_missing_bad")
        """)

    def test_partial_stack_and_transfer(self):
        self.lua("""
            local sec="ammo_9x19_fmj_verybad"
            local obj=item(sec,6)
            alife_record=noop
            local calls=0
            function alife()
                return {create_ammo=function(_,s,_,_,_,id,n)
                    assert(s=="ammo_9x19_fmj" and id==0 and n==3)
                    calls=calls+1
                    return item(s,7)
                end}
            end
            local parent=obj.parent
            obj.parent=noop
            c.convert(6,sec)
            assert(calls==0 and objs[6])
            obj.parent=parent
            fail=obj
            c.convert(6,sec)
            assert(objs[6] and not objs[7])
            fail=nil
            c.convert(6,sec)
            c.convert(6,sec)
            assert(not objs[6] and objs[7] and calls==2)
        """)

    def test_wheel_filters_maps_and_revalidates(self):
        self.lua("""
            local W={Reset=noop,OnAmmo=noop,OnKeyboard=noop,SwitchNextAmmo=noop,Close=noop,ammo_max=12}
            item_weapon={UIWheelAmmo=W}
            local widget={Show=noop,SetText=noop}
            W.extended=widget
            for _,k in ipairs({"box","box_txt_r","box_icon_r","box_hl_1","box_hl_2","box_icon",
                "box_icon_tmp","box_num","box_txt"}) do
                W[k]=setmetatable({},{__index=function() return widget end})
            end
            local list={"ammo_first","ammo_first_verybad","ammo_first_bad"}
            for i=4,15 do list[i]="ammo_lz_"..i end
            utils_item={get_ammo=function() return list end}
            utils_xml={set_icon=noop}
            ui_item={get_sec_name=tostring}
            local carried={}
            for i,k in ipairs(list) do carried[i]=item(k,20+i) end
            db.actor.iterate_inventory=function(_,f) for _,v in pairs(carried) do f(nil,v) end end
            db.actor.active_item=function() return gun end
            db.actor.reload_weapon=noop
            gun.get_ammo_type=function() return 0 end
            gun.weapon_in_grenade_mode=noop
            gun.unload_magazine=noop
            gun.set_ammo_type=function(_,n) selected=n end
            lz_ammo.install()
            W:Reset(gun)
            assert(#W.lz_options==13 and W.lz_map[2]==4)
            W:OnKeyboard(5,7)
            W:OnAmmo(W.key[1])
            assert(selected==8)
            W:OnKeyboard(5,7)
            assert(W.lz_map[1]==15 and not W.key[2])
            carried[15]=nil
            W:OnAmmo(W.key[1])
            assert(selected==8)
            W:SwitchNextAmmo()
            assert(selected==3)
        """)


@unittest.skipUnless(os.getenv('LZ_GAME'),'needs local Anomaly')
class Patch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        game=Path(os.environ['LZ_GAME'])
        cls.scripts={}
        cls.files=build.generate(game,cls.scripts)
        cls.info=build.ammo_lab.scan(game)

    def test_package_reproducible(self):
        packaged=set(payload.files())
        self.assertIn(ft.LUA,packaged)
        self.assertEqual(ft.LUA.read_bytes().replace(b'\r\n',b'\n'),self.scripts[ft.LUA])
        for name,expected in self.files.items():
            f=build.OUT/name
            self.assertIn(f,packaged)
            self.assertEqual(f.read_bytes().replace(b'\r\n',b'\n'),expected,name)

    def test_roster_properties_and_supply(self):
        configs={}
        for path in sorted((Path(os.environ['LZ_GAME'])/'configs/items/weapons').glob('*.ltx')):
            configs.update(build.parse(path))
        roster=ft.roster(configs,self.info['guns'])
        self.assertEqual(set(roster.values()),set(ft.LABELS))
        self.assertEqual(len(ft.PARTS),90)
        self.assertEqual(set(self.info['guns'])-set(roster),{'stationary_mgun','mounted_weapon'})
        fields=dict(ZoomCamDispersion='zoom_cam_dispersion',CamDispersion='cam_dispersion',
                    CamMaxAngleVert='cam_max_angle',CamMaxAngleHorz='cam_max_angle_horz',
                    CamStepAngleHorz='cam_step_angle_horz',CamRelaxSpeed='cam_relax_speed',
                    CamDispersionInc='cam_dispersion_inc',weight='inv_weight')
        for k,part in ft.PARTS.items():
            for name,data in self.files.items():
                if not name.startswith('items/trade/'):continue
                shop=name.split('mod_trade_')[1].split('_lz_')[0]
                found=k+' = ' in data.decode()
                self.assertEqual(found,shop=='stalker_owl' or (shop in part.shops.split()
                    and (shop!='stalker_sidorovich' or part.rank<=2)),(k,shop))
                if found:
                    section=data.decode().split(k+' = ')[0].split('![supplies_')[-1].split(']')[0]
                    self.assertEqual(int(section),part.rank)
            for sec,group in roster.items():
                if group==part.group and part.slot!='device':
                    self.assertGreater(float(build.lookup(configs,sec,fields[part.stat])),0,(k,sec))

    def test_all_lists(self):
        data=self.files['mod_system_lz_arsenal.ltx'].decode()
        self.assertNotIn('_bad',data)
        self.assertNotIn('_verybad',data)
        for group in ('guns','upgrades'):
            for sec,row in self.info[group].items():
                block=data.split('!['+sec+']\n',1)[1].split('\n\n',1)[0]
                ids=re.search(r'^ammo_class = (.*)',block,re.M)[1].split(', ')
                self.assertEqual(ids,row['base']+list(map(build.section,row['extra'])),sec)
                self.assertEqual(len(ids),len(set(ids)))
        self.assertEqual(data.count('[ammo_lz_'),84)

    def test_sources(self):
        shops=b'\n'.join(v for k,v in self.files.items() if k.startswith('items/trade/'))
        loot=self.files['items/settings/mod_death_generic_lz_arsenal.ltx']
        craft=self.files['items/settings/mod_craft_lz_arsenal.ltx']
        self.assertEqual(craft.count(b'!x_ammo_'),41)
        for key,row in self.info['profiles'].items():
            if not row['native']:
                name=build.section(key).encode()+b' = '
                self.assertIn(name,shops)
                self.assertIn(name,loot)
        for name,f in self.files.items():
            if name.endswith('.ltx'):
                for line in f.splitlines():
                    if b'_bad' in line or b'_verybad' in line:
                        self.assertTrue(line.startswith(b'!ammo_'),line)
