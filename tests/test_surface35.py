"""No renderer. Verify stock mesh references, UI rectangles and live Lua actions."""
import os
from pathlib import Path
import re
import struct
import sys
import unittest
from xml.etree import ElementTree as ET
import test_runtime
import test_special

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import fitting_lab
import economy
from payload import MOD,content
DATA=MOD/'gamedata'
CFG=DATA/'configs'
GAME=os.getenv('LZ_GAME')
MESHES=os.getenv('LZ_MESHES')

class Assets(unittest.TestCase):
    def test_atlas_resources(self):
        for name in ('lz_gear','lz_terminal'):
            buf=content(DATA/f'textures/ui/{name}.dds')
            self.assertEqual(struct.unpack_from('<2I',buf,12),(1024,1024))
            self.assertEqual(struct.unpack_from('<4I',buf,92),(0xff0000,0xff00,0xff,0xff000000))
        sheet=ET.parse(CFG/'ui/textures_descr/ui_lz_terminal.xml').find('file')
        sprites={}
        for node in sheet:
            k=node.get('id')
            self.assertNotIn(k,sprites)
            x,y,w,h=[int(node.get(a)) for a in ('x','y','width','height')]
            self.assertTrue(x+w<=1024 and y+h<=1024 and min(w,h)>0)
            for x1,y1,w1,h1 in sprites.values():
                self.assertTrue(x+w<=x1 or x1+w1<=x or y+h<=y1 or y1+h1<=y)
            sprites[k]=x,y,w,h
        for caption in ('st_lz_home_tab','st_lz_finance','st_lz_armory','lz_btn'):
            for tag in 'edht':self.assertIn(caption+'_'+tag,sprites)
        for node in ET.parse(CFG/'ui/lz_terminal.xml').getroot():
            if node.find('texture') is not None and not node.tag.startswith('button'):
                self.assertIn(node.findtext('texture'),sprites)

    @unittest.skipUnless(GAME and MESHES,'requires local configs and meshes')
    def test_ogf_and_cells(self):
        src=(DATA/'scripts/lz_furniture.script').read_text('cp1251')
        props=re.findall(r'\{"(\w+\\\\[^"]+)",',src)
        self.assertEqual(len(props),10)
        for name in props:
            p=(DATA/'meshes' if name.startswith('lz') else Path(MESHES))/'dynamics'/(name.replace('\\\\','/')+'.ogf')
            self.assertEqual(p.read_bytes()[8:10],b'\x04\x0a')
            self.assertTrue(fitting_lab.bones(p))
        db={}
        for p in sorted((Path(GAME)/'configs/items').rglob('*.ltx')):
            if 'trade' not in p.parts:db.update(economy.parse(p))
        own=economy.parse(CFG/'mod_system_lz_arsenal.ltx')|economy.parse(CFG/'mod_system_lz_clothes.ltx')|economy.parse(CFG/'mod_system_lz_notes.ltx')
        db.update(own)
        atlas=(DATA/'textures/ui/lz_gear.dds').read_bytes()[128:]
        seen=set()
        cells=set()
        expected={k for k in own if k.startswith(('ammo_lz_','lz_'))}
        entries=re.split(r'(?m)^!\[([^\]]+)\]\n',(CFG/'mod_system_zz_lz_surface.ltx').read_text())
        self.assertEqual(len(expected),217)
        self.assertEqual(len([s for s in expected if s.startswith('ammo_lz_')]),84)
        models=set()
        self.assertEqual(set(entries[1::2]),expected)
        for k,raw in zip(entries[1::2],entries[2::2]):
            row=dict(line.split(' = ') for line in raw.splitlines() if ' = ' in line)
            self.assertEqual(row['icons_texture'],r'ui\lz_gear')
            p=(DATA/'meshes' if row['visual'].startswith(r'dynamics\lz') else Path(MESHES))/row['visual'].replace('\\','/')
            if k.startswith('lz_notes_'):
                self.assertEqual(economy.lookup(db,k,'can_trade'),'false')
                self.assertEqual(economy.lookup(db,k,'quest_item'),'false')
                self.assertIsNone(economy.lookup(db,k,'use1_functor'))
            self.assertEqual(p.name,k+'.ogf')
            self.assertEqual(fitting_lab.bones(p),['lz_root'])
            model=content(p)
            self.assertNotIn(model,models)
            models.add(model)
            x,y=int(row['inv_grid_x']),int(row['inv_grid_y'])
            width=int(economy.lookup(db,k,'inv_grid_width'))
            self.assertEqual(economy.lookup(db,k,'inv_grid_height'),'1')
            self.assertTrue(x+width<=20 and y<20)
            for j in range(width):
                self.assertNotIn((x+j,y),cells)
                cells.add((x+j,y))
            pixels=b''.join(atlas[(1024*r+x*50)*4:(1024*r+(x+width)*50)*4] for r in range(y*50,y*50+50))
            self.assertTrue(any(pixels[3::4]))
            self.assertNotIn(pixels,seen)
            seen.add(pixels)

class LiveUI(unittest.TestCase):
    def setUp(self):
        runtime=test_runtime.Runtime()
        runtime.setUp()
        self.lua=runtime.run_lua
        self.lua("""
        function vector2()return {set=function(_,x,y)return {x=x,y=y}end} end
        Frect=vector2;super=noop;GetARGB=function(_,red)return red end
        ui_events={BUTTON_CLICKED=1}
        local function widget(_,name)
            return {key=name,Show=function(o,v)o.visible=v end,SetTextColor=noop,SetEllipsis=noop,SetTextComplexMode=noop,
                SetText=function(o,v)o.text=v end,SetTextureColor=function(o,v)o.tint=v end,
                TextControl=function(o)return o end,SetWndPos=function(o,v)o.x=v.x;o.y=v.y end,
                SetWndSize=function(o,v)assert(o.x+v.x<=792 and o.y+v.y<=700);o.w=v.x;o.h=v.y end}
        end
        function CScriptXmlInit()
            return {ParseFile=noop,InitFrame=widget,InitStatic=widget,InitTextWnd=widget,Init3tButton=widget}
        end
        function window(cls)
            local w=setmetatable({Register=noop,AddCallback=noop,SetWndRect=noop},{__index=cls})
            w:__init()
            for i,a in ipairs(w.buttons) do
                for j,b in ipairs(w.buttons) do
                    if i<j then assert(a.x+a.w<=b.x or b.x+b.w<=a.x or a.y+a.h<=b.y or b.y+b.h<=a.y) end
                end
            end
            return w
        end
        """)
    def test_all_tabs_and_offline(self):
        self.lua("""
        local w=window(UILZFinance)
        local a=window(UILZArmory)
        local h=window(UILZHome)
        lz_comms.sync=function()return {zone=true,bank=false}end
        w:Refresh()
        assert(w.panel.values[2][1].text=="1000 RUB" and w.panel.values[2][2].text=="0 RUB")
        assert(w.panel.values[6][1].text=="—" and w.panel.values[7][1].text=="—")
        assert(not w.buttons[9].visible and not w.buttons[10].visible)
        w.actions[6]()
        assert(w.index==2 and w.panel.select.y==253)
        w.actions[3]()
        assert(not w.panel.select.visible and not w.panel.values[2][1].visible)
        assert(#h.panel.cells==24 and #a.buttons==15)
        lz_panel.cargo(h,15,3)
        assert(h.panel.cells[15].tint==163 and h.panel.cells[18].tint==232 and h.panel.cells[19].tint==65)
        lz_panel.reset(h,{zone=true})
        assert(not h.panel.cells[18].visible)
        """)
    def test_note_roundtrips_and_inventory(self):
        self.lua("""
        local bag={}
        function db.actor:iterate_ruck(fn)
            for _,obj in pairs(bag)do fn(self,obj) end
        end
        function alife_create(sec,actor)
            assert(actor==db.actor)
            bag[42]={id=function()return 42 end,section=function()return sec end}
            return {id=42}
        end
        function alife_release(obj)
            if broken then return false end
            assert(bag[42]==obj)
            bag[42]=nil
            return true
        end
        lz_ruck.accepts=function()return not full end
        lz_comms.sync=function()return {zone=false,bank=false}end
        lz_cashier.nearby=function()end
        local w=window(UILZFinance)
        local d={};send("save_state",d)
        for _,k in ipairs({"USD","EUR","UAH"})do d.living_zone.paper[k]=10 end
        d.living_zone.lots.BTC=17
        send("load_state",d)
        w.actions[2]()
        for _,code in ipairs({"RUB","USD","EUR","UAH"}) do
            local before=c.cash(code)
            local quote=c.note_offer(code,false)
            assert(quote and quote.n==before)
            full=true
            assert(not c.note_confirm(quote) and c.cash(code)==before)
            full=false
            assert(w.buttons[15].visible and not w.buttons[16].visible)
            w.actions[15]();w.actions[9]()
            assert(not bag[42] and c.cash(code)==before)
            w.actions[15]();w.actions[10]()
            assert(c.cash(code)==0 and not c.note_confirm(quote))
            assert(bag[42]:section()=="lz_notes_"..string.lower(code))
            local q=c.note_offer(code,true)
            local obj=bag[42];bag[42]=nil
            assert(not c.note_confirm(q))
            bag[42]=obj
            broken=true
            assert(not c.note_confirm(q) and c.cash(code)==0)
            broken=false
            local saved={};send("save_state",saved);send("load_state",saved)
            assert(not c.note_confirm(q) and c.cash(code)==0)
            assert(w.buttons[16].visible)
            w.actions[16]();w.actions[10]()
            assert(c.cash(code)==before and not bag[42] and not c.note_offer(code,true))
            assert(c.balance(code)==0 and c.balance("BTC")==17)
            w.actions[6]()
        end
        assert(not c.note_offer("BTC",false) and not c.note_offer("ETH",true))
        alife_create=function()error("failed")end
        assert(not c.note_confirm(c.note_offer("RUB",false)) and c.cash("RUB")==1000)
        """)
    def test_physical_placement_and_reload(self):
        self.lua("""
        local r={owned=true,rack=true,bed=true,a={x=0,y=0,z=0},b={x=5,y=0,z=5},box={id=11,name="stash"}}
        local store={lz_homes={version=1,entries={[lz_home.sites[1].id]=r}}}
        lz_home.load_state(store)
        local position={x=1,y=0,z=1}
        db.actor.position=function()return position end
        db.actor.direction=function()return {x=1,z=0} end
        lz_shelter.box=function()return {position=function()return {x=4,z=4}end}end
        level.present=function()return true end
        level.name=function()return "l01_escape" end
        local attached={}
        local function spawn(id,path)
            assert(not attached[id] and path:find("dynamics"))
            attached[id]={set_position=function(t,x,y,z)t.x=x end,ph_freeze=function(t,v)t.frozen=v end}
            return attached[id]
        end
        level.add_attachment=spawn
        level.get_attachment=function(k)return attached[k]end
        level.remove_attachment=function(k)attached[k]=nil end
        getFS=function()return {exist=function()return true end}end
        local f=lz_furniture
        assert(not f.place(1,"radio",false))
        assert(f.place(1,"bed",false) and attached.lz_room_1_bed.frozen)
        assert(not f.place(1,"rack",false))
        position.x=4.4
        assert(not f.place(1,"bed",false))
        position.x=2
        assert(f.place(1,"rack",false))
        local d={}
        lz_home.save(d)
        attached={}
        lz_home.load_state(d)
        local restore
        RegisterScriptCallback=function(_,fn)restore=fn end
        f.on_game_start();restore();restore()
        assert(attached.lz_room_1_bed.x==1.9 and attached.lz_room_1_rack.x==2.9)
        assert(f.place(1,"rack",true) and not attached.lz_room_1_rack and lz_home.get(1).rack)
        """)
    def test_no_remote_or_invalid_placement(self):
        self.lua("""
        lz_home.get=function()return {owned=true} end
        lz_home.here=function()return 2 end
        assert(not lz_furniture.place(1,"bed",false))
        assert(not lz_furniture.place(1,"../invalid",false))
        """)

class Shelf(unittest.TestCase):
    def setUp(self):
        o=test_special.Orders()
        o.setUp()
        self.lua=o.lua
        self.lua("""
            start()
            room={owned=true,box={id=90},report={rows={test={count=11}}}}
            local box={id=function()return 90 end}
            lz_home.here=function()return 2 end
            lz_home.get=function()return room end
            lz_shelter.box=function()return box end
            lz_shelter.scan=function()return true end
            lz_comms.status=function()return {zone=not offline} end
            lz_patrol.status=function()return 0 end
            assert(o.confirm(o.offer("buy",x)))
            h=48;assert(o.confirm(o.offer("courier")))
            function stock()return lz_shelf.status(2,room)end
        """)
    def test_hold_cancel_and_replay(self):
        self.lua("""
            local q=stock()
            assert(q.need==2 and q.free==2)
            offline=true
            assert(not lz_shelf.toggle(2,q.id,q.rev))
            offline=false
            assert(lz_shelf.toggle(2,q.id,q.rev))
            assert(not lz_shelf.toggle(2,q.id,q.rev))
            assert(not lz_shelf.accepts(2,"test"))
            local d=save();send("load_state",d)
            local v=stock()
            assert(v.held==2 and v.free==0 and lz_shelf.toggle(2,v.id,v.rev))
            assert(stock().held==0)
            room.rack=true
            assert(stock().free==26)
        """)
    def test_full_no_debit_and_expiration(self):
        self.lua("""
            room.report.rows.test.count=12
            local q=stock()
            assert(not lz_shelf.toggle(2,q.id,q.rev))
            h=72
            local cash=c.cash('USD')
            local ticket,why=o.offer("issue")
            assert(not ticket and why=="shelf" and items==0 and c.cash('USD')==cash)
            room.report.rows.test.count=11
            assert(lz_shelf.toggle(2,q.id,q.rev))
            h=144
            assert(stock().held==0 and stock().need==0)
        """)
