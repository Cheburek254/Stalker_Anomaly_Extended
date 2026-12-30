from pathlib import Path
import os
import re
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import scenarios
import clothes
import payload
from xml.etree import ElementTree as ET
from economy import parse,lookup

GAME=os.getenv('LZ_GAME')


class Grid(unittest.TestCase):
    def setUp(self):
        self.vm=scenarios.engine('lz_grid','lz_ruck','lz_pack','lz_grid_ui','lz_clothing')
        self.lua=self.vm.execute
        self.lua("""
            m=lz_grid
            function it(id,w,h,tag)
                return {sec=tag or "i"..id,id=id,w=w or 1,h=h or 1,stack=tag,mass=1}
            end
            shape=m.shape("equ_small_pack",true)
            function assertValid(g)
                local seen={}
                for _,id in ipairs(g.ids) do
                    local b=g.blocks[id]
                    assert(b and not seen[id])
                    seen[id]=true
                    assert(#b.ids<=4)
                    if b.z~="overflow" then
                        assert(g.pos[id].sec==g.items[id].sec)
                        for x=b.x,b.x+b.w-1 do for y=b.y,b.y+b.h-1 do
                            assert(x<=g.shape[b.z][1] and y<=g.shape[b.z][2])
                            assert(m.at(g,b.z,x,y)==b)
                        end end
                    else assert(not g.pos[id]) end
                end
                for _,b in pairs(g.cells) do
                    for _,id in ipairs(b.ids) do assert(g.blocks[id]==b) end
                end
            end
        """)

    def test_move_rotate_pin_and_restore(self):
        self.lua("""
            local items={it(1,5,2),it(2,2,1),it(3)}
            local g=m.build(shape,items)
            assert(m.move(g,2,'left',1,1,true))
            assert(m.move(g,3,'pockets',4,1,false))
            assert(not m.move(g,2,'pockets',1,1,false))
            assert(not m.move(g,1,'pack',3,1,false))
            assert(not m.move(g,3,'pack',2,1,false))
            assert(not m.move(g,1,'pack',1,0,false))
            assert(m.move(g,1,'pack',5,1,true))
            assert(m.pin(g,1))
            assert(not m.move(g,1,'pack',1,1,false))
            assertValid(g)
            local a=m.build(shape,items,g.pos,true)
            assert(a.pos[1].rot and a.pos[1].pin and a.pos[1].x==5)
            items[1]=it(1,6,2,'reused')
            local b=m.build(shape,items,g.pos)
            assert(b.pos[1].sec=='reused' and not b.pos[1].pin)
            items[1].w=7
            local c=m.build(shape,items,b.pos)
            assert(c.blocks[1].z=='overflow')
            assertValid(c)
        """)

    def test_stacks_and_partial_transfers(self):
        self.lua("""
            local items={}
            for i=1,5 do items[i]=it(i,2,1,'box') end
            local g=m.build(shape,items)
            assert(#g.blocks[1].ids==4 and g.blocks[5]~=g.blocks[1])
            assert(m.move(g,2,'left',1,1,true))
            assert(m.split(g,1))
            assert(#g.blocks[1].ids==3 and #g.blocks[4].ids==1)
            local a=m.build(shape,items,g.pos)
            assert(a.blocks[4]~=a.blocks[1] and a.pos[1].rot)
            assertValid(a)
            local b=m.build(m.shape(nil,false),{it(1),it(2),it(3)})
            local incoming={it(4,2),it(5),it(6)}
            assert(not m.batch(b,incoming,100,false))
            local c,ids=m.batch(b,incoming,2,true)
            assert(#ids==1 and ids[1]==5 and not b.pos[5])
            assert(not m.admit(c,it(5),5))
            assert(not m.admit(b,it(8),0))
            assert(m.admit(b,it(8),1))
            assertValid(b);assertValid(c)
        """)

    def test_random_reconcile(self):
        self.lua("""
            math.randomseed(18)
            local items={}
            for i=1,40 do items[i]=it(i,i%3+1,i%2+1,i%4==0 and 'stack'..(i%3) or nil) end
            local saved={}
            for j=1,180 do
                local area=m.shape(({false,'equ_small_pack','equ_tourist_pack'})[j%3+1],j%4~=0)
                local g=m.build(area,items,saved,j%7==0)
                assertValid(g)
                for k=1,12 do
                    local id=math.random(#items)
                    if k==1 then m.pin(g,id)
                    elseif k==2 then m.split(g,id)
                    else m.move(g,id,'pack',math.random(7),math.random(7),k%2==0) end
                    assertValid(g)
                end
                saved=g.pos
            end
        """)

    def runtime(self):
        self.lua("""
            function noop() end
            hooks={}
            function RegisterScriptCallback(k,f) hooks[k]=f end
            game={translate_string=tostring}
            actor_menu={set_msg=function(_,s) msg=s end}
            function SYS_GetParam(typ,k,f,def)
                if f=="quest_item" then return k=="quest" end
                if f=="inv_grid_width" and k=="gun" then return 5 end
                if f=="inv_grid_height" and k=="gun" then return 2 end
                if f=="box_size" then return 10 end
                return def
            end
            function IsAmmo(o) return o:section()=="ammo" end
            IsItem=noop
            objects={}
            function obj(id,k)
                local o={id=function()return id end,section=function()return k end,
                    weight=function()return 1 end,condition=function()return 1 end,
                    ammo_get_count=function() return 10 end,get_additional_max_weight=function()return 5 end}
                objects[id]=o
                return o
            end
            level={object_by_id=function(id)return objects[id] end}
            ruck={}
            cap=10
            a={iterate_belt=noop,get_actor_max_weight=function()return cap end,get_total_weight=function()return 0 end,
                item_in_slot=function(_,slot) if slot==13 then return pack end end,
                cast_Actor=function()return {conditions=function()return {BoosterForEach=noop} end} end}
            db={actor=a}
            function a:iterate_ruck(fn)
                for _,o in pairs(ruck) do fn(a,o) end
            end
            npc=obj(100,"box")
            stock={indx_id={},GetCell_ID=function(self,id)return self.indx_id[id] end}
            u={CC={npc_trade=stock,npc_bag=stock},mode="loot",GetPartner=function()return npc end,
                Cond_Move=function()return true end,Reset=noop,UpdateInventories=noop,Update=noop,OnKeyboard=noop,
                ParseInventory=function()local t={} for _,o in pairs(ruck)do t[#t+1]=o end return t end}
            paid=0
            function u:TMode_Buy() paid=paid+1 end
            function u:Action_Move(o,k)
                assert(k=="npc_bag" and not ruck[o:id()])
                ruck[o:id()]=o
                stock.indx_id[o:id()]=nil
            end
            ui_inventory={UIInventory=u}
            r=lz_ruck
            r.on_game_start()
            hooks.actor_on_first_update()
            hooks.actor_on_first_update()
        """)

    def test_capacity_trade_pickup_loot(self):
        self.runtime()
        self.lua("""
            for i=1,3 do ruck[i]=obj(i,"key") end
            obj(4,"gun");obj(5,"five");obj(6,"six")
            stock.indx_id={[4]=1,[5]=2,[6]=3}
            u:TMode_Buy();assert(paid==0)
            u:LMode_TakeAll()
            assert(ruck[5] and stock.indx_id[4] and stock.indx_id[6])
            u:Action_Move(objects[6],"npc_bag");assert(not ruck[6])
            local flags={ret_value=true}
            hooks.actor_on_item_before_pickup(objects[6],flags)
            assert(not flags.ret_value)
            flags.ret_value=true
            hooks.actor_on_item_before_pickup(obj(7,'quest'),flags)
            assert(flags.ret_value)
            pack=obj(10,"equ_small_pack")
            cap=-4
            u:TMode_Buy();assert(paid==0 and msg=="st_lz_grid_heavy")
            cap=10
            u:TMode_Buy();assert(paid==1)
            local o=obj(15,"ammo")
            assert(r.item(o).stack)
            o.ammo_get_count=function()return 3 end
            assert(not r.item(o).stack)
        """)

    def garments(self):
        self.runtime()
        cfg=(clothes.ROOT/'mod/gamedata/configs/mod_system_lz_clothes.ltx').read_text('ascii')
        data={}
        for section in cfg.split('\n\n')[1:]:
            head,*lines=section.splitlines()
            name=head.split('[')[1].split(']')[0]
            row=data[name]={}
            for line in lines:
                attr,_,value=line.partition(' = ')
                row[attr]=float(value) if attr=='lz_bonus' else value
        self.vm.globals().garments=self.vm.table_from(data,recursive=True)
        self.lua("""
            local old=SYS_GetParam
            function SYS_GetParam(typ,k,f,def)
                local row=garments[k]
                if f=="inv_grid_width" and row and (row.lz_slot=="lower" or row.lz_slot=="upper") then return 2 end
                if k=="equ_small_pack" and f=="slot" then return 12 end
                if k=="equ_small_pack" and (f=="inv_grid_width" or f=="inv_grid_height")then return 2 end
                if row and row[f] then return row[f] end
                return old(typ,k,f,def)
            end
            walk=14
            base=10
            game_difficulties={get_game_factor=function()return base end}
            function a:get_actor_max_walk_weight()return walk end
            function a:set_actor_max_walk_weight(v)walk=v end
            function a:set_actor_max_weight(v)cap=v end
            function a:item_in_slot(n) if n==13 then return pack elseif n==7 then return body end end
            lz_clothing.on_game_start()
            function wear(id) return r.command("wear",id) end
        """)

    def test_wear_fullbody_and_save(self):
        self.garments()
        self.lua("""
            pack=obj(11,"equ_tourist_pack")
            body=obj(20,"army_outfit")
            ruck[1]=obj(1,"lz_cloth_courier")
            ruck[2]=obj(2,"lz_cloth_tech")
            ruck[3]=obj(3,"lz_cloth_boots")
            ruck[4]=obj(4,"lz_cloth_grip")
            ruck[5]=obj(5,"five")
            for id=1,4 do assert(wear(id)) end
            assert(cap==17 and walk==21)
            local g=r.current()
            assert(g.shape.upper[1]==2 and g.shape.upper[2]==2 and g.shape.lower[1]==3)
            assert(g.blocks[1].z=='wear' and not g.pos[1] and cap==17)
            assert(not r.command("turn",1))
            assert(r.command('move',5,{z='upper',x=2,y=2}))
            local save={}
            hooks.save_state(save)
            hooks.load_state(save)
            assert(r.current().layers.bonus==7 and cap==17 and walk==21)
            cap=10;walk=14
            assert(r.current().layers.bonus==7 and cap==17 and walk==21)
            u.CC.actor_trade={indx_id={[1]=1}}
            u:TMode_Sell()
            assert(msg=="st_lz_grid_remove")
            body=obj(21,"novice_outfit")
            g=r.current()
            assert(g.layers.mode=="coat" and g.layers.bonus==6 and not g.items[1].worn)
            assert(not wear(1) and cap==16)
            body=obj(22,"scientific_outfit")
            g=r.current()
            assert(cap==10 and walk==14 and g.layers.mode=="full")
            assert(g.shape.lower[1]==1 and g.shape.upper[1]==1)
            for i=1,4 do assert(not wear(i) and not g.items[i].worn and ruck[i]) end
            body=obj(23,"exo_outfit")
            assert(r.current().shape.upper[1]==2 and not wear(1))
            body=nil
            assert(r.current().layers.bonus==0)
            assert(wear(1) and cap==11)
            ruck[1]=obj(1,"lz_cloth_field")
            assert(r.current().layers.bonus==0 and cap==10)
        """)

    def test_mixed_faction_max_capacity_reload(self):
        self.garments()
        self.lua("""
            pack=obj(11,"equ_tourist_pack")
            for id,key in ipairs({"bastion","patrol","march","oath"}) do
                ruck[id]=obj(id,"lz_cloth_"..key)
                assert(wear(id))
            end
            for j=1,2 do
                local save={}
                hooks.save_state(save)
                hooks.load_state(save)
                assert(r.current().layers.bonus==12 and cap==22 and walk==26)
            end
        """)

    def test_no_pack_first_purchase_and_swap(self):
        self.garments()
        self.lua("""
            local gear=obj(1,"lz_cloth_courier")
            stock.indx_id={[1]=1}
            u:TMode_Buy()
            assert(paid==1)
            ruck[1]=gear
            assert(r.current().overflow==1)
            assert(wear(1) and cap==11)
            for i=2,9 do ruck[i]=obj(i,"key") end
            assert(r.current().overflow==0)
            assert(not wear(1) and r.current().items[1].worn and cap==11)
            local flags={ret_value=true}
            hooks.actor_on_item_before_pickup(obj(11,"equ_small_pack"),flags)
            assert(flags.ret_value)
            pack=objects[11]
            ruck[12]=obj(12,'lz_cloth_field')
            assert(wear(12))
            assert(r.current().items[12].worn and not r.current().items[1].worn and cap==12)
            assert(wear(12) and cap==10)
        """)

    @unittest.skipUnless(GAME,"needs Anomaly 1.5.3")
    def test_all_outfits_and_garments(self):
        self.garments()
        generated=clothes.generate(Path(GAME))
        for k,b in generated.items():
            path=clothes.ROOT/'mod/gamedata/configs'/k
            self.assertIn(path,payload.files())
            self.assertEqual(path.read_bytes().replace(b'\r\n',b'\n'),b)
        data=self.vm.globals().garments
        self.assertEqual(len([s for s in data if data[s].lz_layers]),161)
        self.assertEqual(len([s for s in data if data[s].lz_layers=='full']),128)
        for k in ('stalker_outfit','scientific_outfit','army_nosorog_outfit','exo_outfit','nbc_outfit'):
            self.assertEqual(data[k].lz_layers,'full')
        self.assertIsNone(data['helm_battle'])
        labels={el.attrib['id'] for el in ET.fromstring(generated['text/rus/st_lz_clothes.xml'])}
        for key,slot,name,price,mass,bonus,pocket,rank in clothes.ITEMS:
            sec='lz_cloth_'+key
            self.assertIn('st_'+sec+'_desc',labels)
            self.assertEqual(data[sec].lz_slot,slot)
            for shop,limit in clothes.MERCHANTS.items():
                trade=clothes.ROOT/f'mod/gamedata/configs/items/trade/mod_trade_{shop}_lz_arsenal.ltx'
                self.assertEqual(sec+' = ' in trade.read_text('ascii'),rank<=limit)
        self.lua("""
            pack=obj(11,"equ_small_pack")
            for k,t in pairs(garments) do
                if t.lz_slot then
                    ruck[9]=obj(9,k)
                    assert(wear(9) and r.current().layers.bonus==t.lz_bonus)
                    assert(wear(9) and cap==10)
                end
            end
        """)

    def test_save_gear_swap_and_reload(self):
        self.runtime()
        self.lua("""
            pack=obj(10,"equ_small_pack")
            ruck[3]=obj(3,'gun')
            assert(r.command('turn',3))
            assert(r.command('pin',3))
            local data={}
            hooks.save_state(data)
            assert(data.lz_ruck.pos[3].rot)
            r.command('pin',3)
            assert(data.lz_ruck.pos[3].pin)
            hooks.load_state(data)
            assert(r.current().pos[3].pin)
            pack=nil
            assert(r.current().overflow==1 and ruck[3])
            pack=objects[10]
            hooks.load_state({lz_ruck={version=20}})
            assert(not r.current().pos[3].pin)
            local saved={version=1,pos={[3]={sec='gun',z='pack',x=-1,y=4,pin=true}}}
            hooks.load_state({lz_ruck=saved})
            assert(r.current().pos[3].x==1)
        """)

    def test_drop_delay_and_recovery(self):
        self.runtime()
        self.lua("""
            pack=obj(10,'equ_small_pack')
            local original=pack
            ruck[1]=obj(1,'gun');ruck[2]=obj(2,'key');ruck[3]=obj(3,'quest')
            assert(r.command('move',2,{z='pockets',x=1,y=1}))
            local box=obj(23,'inv_backpack')
            local cargo={}
            local tag
            function se_save_var(_,_,_,v)tag=v end
            function se_load_var()return tag end
            function time_global() return 12 end
            function alife_create()return {id=23} end
            function CreateTimeEvent(_,_,_,fn,t) event=function()return fn(t) end end
            a.position=function()return {distance_to=function()return 1 end} end
            a.level_vertex_id=noop;a.game_vertex_id=noop
            box.position=a.position
            level.map_add_object_spot_ser=noop
            function a:transfer_item(o,dst)
                assert(dst==box)
                if o==pack then pack=nil;return end
                assert(ruck[o:id()])
                cargo[o:id()]=o
                ruck[o:id()]=nil
            end
            function box:iterate_inventory_box(fn) for _,v in pairs(cargo) do fn(box,v) end end
            assert(lz_pack.drop() and not lz_pack.drop())
            assert(not event() and ruck[1])
            cargo[10]=original
            assert(event() and cargo[1]==objects[1] and ruck[2] and ruck[3] and not cargo[3])
            assert(event() and ruck[2])
            npc=box
            function a:move_to_slot(o,n) assert(n==13);pack=o;ruck[o:id()]=nil end
            stock.indx_id={[10]=1,[1]=2}
            u:LMode_TakeAll()
            assert(pack==original and not ruck[1])
            u:LMode_TakeAll()
            assert(ruck[1] and ruck[2] and ruck[3])
        """)

    @unittest.skipUnless(GAME,"needs Anomaly 1.5.3")
    def test_native_cell_methods_and_mouse(self):
        self.runtime()
        src=(Path(GAME)/'scripts/utils_ui.script').read_text('cp1251')
        self.lua("UICellContainer={}")
        for name in ('Reinit','GetCell_ID','GetObj','AddIndex','GetID','AddItem','AddItemInCell','TakeRoom',
                     'IsFreeRoom','Grow','FreeRoom','Callback','GetCell_Focused','Reset'):
            code=re.search(r'^function UICellContainer:'+name+r'\(.*?^end\b',src,re.S|re.M)
            self.assertIsNotNone(code,name)
            self.lua(code[0])
        self.lua("""
            DIK_keys={MOUSE_1=1,DIK_R=2,DIK_L=3,DIK_X=4,DIK_J=5,DIK_ESCAPE=6}
            ui_events={WINDOW_KEY_RELEASED=7,WINDOW_KEY_PRESSED=8}
            function spairs(t) return ipairs(t) end
            function empty_table(t) for k in pairs(t) do t[k]=nil end end
            function vector2()return {set=function(_,x,y)return {x=x,y=y} end} end
            function GetARGB(...)return table.concat({...},'/') end
            function element()
                return {SetTextureColor=function(e,c)e.color=c end,SetTextColor=noop,SetText=noop,
                    InitTexture=noop,SetStretchTexture=noop,SetWndPos=noop,SetWndSize=function(e,v)e.size=v end,
                    Show=function(e,s)e.shown=s end,IsShown=function(e)return e.shown end,
                    GetWidth=function()return 306 end,EnableHeading=noop,SetHeading=function(e,n)e.angle=n end,
                    IsCursorOverWindow=function(e)return e.hover end}
            end
            xml={InitStatic=element,InitTextWnd=element}
            utils_ui={get_utils_xml=function()return xml end}
            utils_xml={screen_ratio=function()return .75 end,align_to_center=noop}
            function UICellItem(container,st,idx)
                local ci=element()
                ci.indx=idx;ci.cell=element();ci.hl=element();ci.ico=element();ci.shadow=element();ci.childs={}
                ci.Update=noop
                function ci:Set(o,area)
                    self.ID=o:id()
                    self.area=area
                    self:Show(true)
                    return true
                end
                function ci:Reset()self.ID=nil;self:Show(false);self.childs={} end
                function ci:AddChild(o) self.childs[o:id()]=true;return true end
                return ci
            end
            local cc=setmetatable({owner=u,grid_size=41,grid_line=2,cols=7,xml=xml,st=element(),
                scroll=element(),path='container',hover={},hold={ico=element()},db={},rKind={},pad=element(),
                cell={},line={},indx_id={},indx_sec={},grid={},disable_callback={},Print=noop,On_Select=noop,
                IsShown=function()return true end,IsCursorOverWindow=function()return true end,
                GetSortMethod=noop,Scroll_Reinit=noop,Scroll_SetPos=noop,ID='actor_bag'}, {__index=UICellContainer})
            u.CC.actor_bag=cc
            u.Picker_Toggle=noop
            pack=obj(9,'equ_small_pack')
            ruck[1]=obj(1,'gun');ruck[2]=obj(2,'bandage');ruck[3]=obj(3,'bandage')
            for _,o in pairs(ruck)do o.name=o.section end
            u:Reset()
            cc:Reinit(u:ParseInventory())
            assert(cc.lz_layout and cc:GetCell_ID(1).area.y==10)
            assert(cc:GetCell_ID(2)==cc:GetCell_ID(3))
            cc:GetCell_ID(1).hover=true
            u:OnKeyboard(2,7)
            assert(cc:GetCell_ID(1).ico.angle>0 and cc:GetCell_ID(1).area.w==2)
            local function drag(id,z,x,y)
                for _,v in ipairs(cc.lz_tiles) do v.el.hover=(v.z==z and v.x==x and v.y==y) end
                u.item_in_hold='actor_bag';cc.hold.idx=cc.indx_id[id];cc.hold.ico:Show(true)
                u:Update()
                assert(cc.lz_drag and cc.lz_drag.to)
                u:OnKeyboard(1,7)
            end
            drag(1,'pack',5,1)
            assert(r.current().pos[1].x==1 and msg=='st_lz_grid_busy')
            drag(2,'pockets',3,1)
            assert(r.current().pos[3].z=='pockets')
            drag(1,'pack',5,1)
            assert(r.current().pos[1].x==5)
            drag(1,'pack',6,1)
            assert(r.current().pos[1].x==5 and msg=='st_lz_grid_bounds')
            cc:Reinit({ruck[2],ruck[3]})
            assert(r.current().pos[1].x==5 and not cc:GetCell_ID(1))
            cc:Reinit(u:ParseInventory())
            pack=nil;u:UpdateInventories()
            assert(cc.lz_layout.overflow==1 and cc:GetCell_ID(1).area.y>=11)
        """)

    @unittest.skipUnless(GAME,"needs Anomaly 1.5.3")
    def test_real_dimensions(self):
        configs={}
        for p in (Path(GAME)/'configs/items').rglob('*.ltx'):
            configs.update(parse(p))
        for sec,expected in [('wpn_ak74',(5,2)),('wpn_svd',(6,2)),('wpn_pm',(2,1)),('medkit',(1,1))]:
            self.assertEqual(tuple(int(lookup(configs,sec,'inv_grid_'+axis)) for axis in ['width','height']),expected)
        for k in ('itm_backpack','equ_small_pack','equ_small_military_pack','equ_military_pack','equ_tourist_pack','kit_hunt'):
            self.assertEqual(lookup(configs,k,'slot'),'12')
