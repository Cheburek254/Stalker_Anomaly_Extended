from pathlib import Path
import os
import re
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import build_ammo as build
import scenarios
import payload


class Arsenal(unittest.TestCase):
    def setUp(self):
        self.lua=scenarios.engine('lz_bench','lz_ammo','lz_clean_ammo').execute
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
            stat={ZoomCamDispersion=1,CamDispersion=1,CamDispersionInc=1}
            for _,k in ipairs({"ZoomCamDispersion","CamDispersion","CamDispersionInc"}) do
                stat["Get"..k]=function() return stat[k] end
                stat["Set"..k]=function(_,v) stat[k]=v end
            end
            function gun:cast_Weapon() return stat end
            b=lz_bench
            kit=item("lz_ak_cover",3)
            c=lz_clean_ammo
        """)

    def test_market_categories(self):
        self.lua("""
            for _,loc in ipairs({"l01_escape","l08_yantar","l05_bar"}) do
                local price=lz_market.regional
                assert(price(loc,7,"ammo_lz_545_bs")==price(loc,7,"ammo_5.45x39_fmj"))
                assert(price(loc,3,"lz_ak_grip")==price(loc,3,"prt_i_ammo"))
            end
        """)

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
        cls.files=build.generate(game)
        cls.info=build.ammo_lab.scan(game)

    def test_package_reproducible(self):
        packaged=set(payload.files())
        for name,expected in self.files.items():
            f=build.OUT/name
            self.assertIn(f,packaged)
            self.assertEqual(f.read_bytes().replace(b'\r\n',b'\n'),expected,name)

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
