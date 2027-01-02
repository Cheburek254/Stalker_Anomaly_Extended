from pathlib import Path
import math
import os
import struct
import sys
import unittest
import test_runtime

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import props35
import fitting_lab
import mounts35
import payload

class Props(unittest.TestCase):
    def test_rigid_props(self):
        for k in props35.NAMES:
            with self.subTest(k=k):
                p=props35.DATA/'meshes/dynamics/lz'/(k+'.ogf')
                self.assertEqual(payload.content(p),props35.encode(k))
                self.assertEqual(fitting_lab.bones(p),['lz_root'])
                parts=dict(fitting_lab.chunks(p.read_bytes()))
                self.assertEqual(parts[1][:2],b'\x04\x0a')
                self.assertEqual(len(parts[16]),247)
                self.assertEqual(struct.unpack_from('<H',parts[16],19)[0],1)
                children=dict(fitting_lab.chunks(parts[9]))
                geom=dict(fitting_lab.chunks(children[0]))
                self.assertEqual(geom[1][:2],b'\x04\x05')
                self.assertEqual(geom[2].split(b'\0'),[b'lz\\field',b'models\\model',b''])
                vs=list(struct.iter_unpack('<14fI',geom[3][8:]))
                self.assertEqual(struct.unpack_from('<II',geom[3]),(1,len(vs)))
                self.assertEqual(fitting_lab.weighted_vertices(p,0),len(vs))
                for v in vs:
                    self.assertTrue(all(map(math.isfinite,v)))
                    self.assertTrue(0<v[12]<1 and 0<v[13]<1)
                    self.assertEqual(v[14],0)
                    self.assertAlmostEqual(math.hypot(*v[3:6]),1,places=5)
                for i,j,h in struct.iter_unpack('<3H',geom[4][4:]):
                    a,b,c=vs[i],vs[j],vs[h]
                    x,y,z=[b[t]-a[t] for t in range(3)]
                    u,v,w=[c[t]-a[t] for t in range(3)]
                    self.assertGreater((y*w-z*v)*a[3]+(z*u-x*w)*a[4]+(x*v-y*u)*a[5],0)

    @unittest.skipUnless(os.getenv('LZ_MESHES') and os.getenv('LZ_GAME'),'needs originals')
    def test_mount_dimensions(self):
        self.assertEqual(mounts35.render(Path(os.environ['LZ_GAME']),Path(os.environ['LZ_MESHES'])),
                         (mounts35.SCRIPTS/'lz_mounts.script').read_bytes().replace(b'\r\n',b'\n'))

    def test_gesture_ownership_blending_interruptions(self):
        r=test_runtime.Runtime()
        r.setUp()
        r.run_lua("""
        local m=lz_motion
        local now,changes,released=0,0,0
        local o={id=function()return 7 end,section=function(s)return s.sec end}
        db.actor.id=function()return 0 end
        db.actor.active_item=function()return o end
        time_global=function()return now end
        game.set_hud_offset=function(part,x,y,z,pitch,yaw,roll,ms)
            assert((part==0 or part==2) and math.abs(x)<.03 and math.abs(y)<.03 and math.abs(z)<.03)
            assert(math.abs(roll)<7 and math.abs(yaw)<3 and math.abs(pitch)<3 and ms==1)
            changes=changes+1
        end
        game.clear_hud_offset=function(_,ms)assert(ms==55);released=released+1 end
        for _,q in ipairs({{"bolt","anm_throw_begin"},{"bolt_bullet","anm_throw"},
            {"wpn_knife","anm_attack"},{"wpn_knife","anm_attack2"},{"wpn_ak74","anm_reload"},
            {"wpn_ak74m","anm_show_empty"}}) do
            local before,cleared=changes,released
            o.sec=q[1]
            local info={anm_name=q[2],anm_speed=1}
            m.play(info,o,npc);m.update()
            assert(changes==before)
            m.play(info,o,db.actor)
            for i=1,130 do now=now+15;m.update() end
            assert(changes>before and released==cleared+1 and info.anm_speed==1)
        end
        local info={anm_name="anm_reload"}
        m.play(info,o,db.actor);m.update()
        local before=changes
        send("load_state",{lz_compat={animation=true}})
        m.play(info,o,db.actor);m.update()
        assert(changes==before)
        """)
    def test_all_mounts(self):
        r=test_runtime.Runtime()
        r.setUp()
        r.run_lua("""
        local total,hud,world=0,0,0
        getFS=function()return {exist=function()return true end}end
        ini_sys={r_bool_ex=function()return false end}
        local record={}
        se_load_var=function(_,_,k)return record[k]end
        se_save_var=function(_,_,k,v)record[k]=v end
        local live={}
        local o={id=function()return 20 end,section=function(s)return s.sec end,
            get_attachment=function(_,k)return live[k]end,
            remove_attachment=function(_,k)assert(live[k]);live[k]=nil end}
        function o:add_attachment(key,path)
            assert(not live[key])
            local a={get_model=function()return path end,
                set_type=function(_,n)if n==0 then hud=hud+1 else world=world+1 end end,
                set_hud_category=function(_,n)assert(n==2)end,
                set_position=function(_,x,y,z)assert(math.abs(x)<.1 and math.abs(y)<.4 and math.abs(z)<1)end,
                set_scale=function(_,x,y,z)assert(x>0 and y>0 and z>0)end}
            live[key]=a;return a
        end
        printf=function(s)error(s)end
        for sec in pairs(lz_mounts.sites) do
            o.sec=sec
            for slot,parts in pairs(lz_fittings.slots[lz_fittings.groups[sec]]) do
                for _,key in ipairs(parts) do
                    local state={[key]={active=true}}
                    record.lz_fittings=state
                    local v=lz_fit_visual
                    total=total+1
                    v.sync(o,state);v.sync(o,state)
                    assert(live['lz_fit_'..slot..'_hands'] and live['lz_fit_'..slot..'_world'])
                    assert(v.toggle(o)==false and not next(live))
                    assert(v.toggle(o)==true and next(live))
                    v.sync(o,{})
                    assert(not next(live))
                end
            end
        end
        assert(total>2400 and hud==total*2 and world==hud)
        """)
