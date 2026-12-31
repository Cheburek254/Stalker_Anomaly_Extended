import tempfile
import unittest
from pathlib import Path

import test_front
import test_runtime
from compat31 import audit


class Compatibility(unittest.TestCase):
    def setUp(self):
        f = test_runtime.Runtime()
        f.setUp()
        self.run_lua = f.run_lua
        self.run_lua("""
            lz_shelter.hour=function()return 0 end
            v=lz_vitals
            x=lz_compat
            t=v.state()
        """)

    def test_independent_and_saved(self):
        self.run_lua("""
            t.seed=1
            assert(lz_health.expose(t,'wound',1))
            local w={vitals={},Refresh=noop}
            local p=lz_vitals_pda
            p.action(w,8);p.draw(w,noop,noop);p.action(w,6);p.action(w,7)
            assert(not x.active('needs') and not x.active('injury') and x.active('animation'))
            assert(not x.switch(9))
            local d={}
            send('save_state',d)
            send('load_state',{})
            assert(x.active('injury') and x.active('needs'))
            send('load_state',d)
            assert(not x.active('injury') and v.state().ill.kind=='wound')
            assert(x.switch(1) and d.lz_compat.injury)
        """)

    def test_external_wounds_never_write_bleeding(self):
        self.run_lua("""
            assert(x.switch(1))
            t.seed=1
            t.training.xp.vitality=600
            ini_sys={r_float_ex=noop}
            db.actor.bleeding=.3
            t.blood=.3
            for _,f in ipairs(hooks.actor_on_hit_callback) do f(db.actor,.5,nil,nil,4) end
            for _,f in ipairs(hooks.actor_on_item_use) do f(nil,'bandage') end
            assert(not t.ill and db.actor.bleeding==.3)
        """)

    def test_external_animation_and_nonstandard_queue(self):
        self.run_lua("""
            t.training.xp.aid=600
            local item_in_use={}
            actor_effects={play_item_fx=function(name)
                item_in_use[1]=name=="medkit" and {[1000]=1} or 55
                return 42
            end}
            lz_physio_hooks.install()
            local play=actor_effects.play_item_fx
            assert(play("medkit")==42 and not item_in_use[1][1000])
            assert(play("bandage")==42 and item_in_use[1]==55)
            x.switch(3)
            assert(play("medkit")==42 and item_in_use[1][1000]==1)
        """)

    def test_overlay_checks_highest_priority_without_execution(self):
        with tempfile.TemporaryDirectory() as work:
            roots = [Path(work)/name for name in ('base', 'mt', 'addon')]
            for root in roots:
                (root/'scripts').mkdir(parents=True)
            file = 'scripts/actor_effects.script'
            (roots[0]/file).write_text('play_item_fx item_in_use')
            (roots[2]/file).write_text('error("should never execute")')
            row = audit(roots)[0]
            self.assertEqual(row[2:4], ['Мод 1', 2])
            self.assertIn('play_item_fx', row[4])
            self.assertIn('замену', row[4])
