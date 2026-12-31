import unittest

import test_family


class Pursuit(unittest.TestCase):
    def setUp(self):
        fixture = test_family.Family()
        fixture.setUp()
        self.run_lua = fixture.run_lua
        self.run_lua("""
            m=lz_pursuit
            online=true
            distance=25
            lz_comms.status=function()return {zone=online,bank=net}end
            function hunt()
                start()
                h=192;assert(f.view().mail[1].msg=='reminder')
                h=240;assert(f.view().mail[2].msg=='negotiation')
                h=288;assert(f.view().mail[3].msg=='final')
                h=336;assert(f.view().hunt.action=='search')
            end
            from='gar_smart_terrain_5_6'
            goal='esc_smart_terrain_4_9'
        """)

    def test_blind_until_delivery_and_wait_outside(self):
        self.run_lua("""
            online=false
            start();h=500
            assert(not f.view().mail and not f.view().hunt)
            online=true
            assert(#f.view().mail==1 and not f.view().hunt)
            h=512;assert(f.view().mail[2].msg=='final')
            h=559;assert(not f.view().hunt)
            h=560;lz_home.here=function()return 1 end
            assert(f.view().hunt.action=='wait_outside')
            local s=f.view()
            assert(not m.sighting(s,goal))
            lz_home.here=noop
            assert(f.view().hunt.action=='search')
            distance=2
            assert(f.confirm(f.offer('family',5,'cash')))
            assert(not f.view().hunt and #f.view().mail==2)
        """)

    def test_stale_evidence_payment_and_truce(self):
        self.run_lua("""
            hunt()
            distance=2
            local q=f.offer('grace','family','cash')
            assert(q.amount==8000)
            local w={Refresh=function(self,msg)lz_family_pda.draw(self,noop,noop,msg)end}
            local act=lz_pda.UILZFinance.Action
            act(w,14);act(w,10);act(w,8);act(w,10)
            assert(w.family.pending.case==q.case)
            act(w,10)
            assert(not f.confirm(q) and not f.offer('grace','family','cash'))
            assert(db.actor.cash==592000 and not f.view().hunt)
            assert(lz_credit.arrears(f.view(),"family")==72000)
            h=383;assert(not f.view().hunt)
            h=384;assert(f.view().hunt.requested==4)
        """)

    def test_witness_one_slot_and_expiry(self):
        self.run_lua("""
            hunt()
            local s=f.view()
            assert(not m.choose(s,8,'a','bandit',3,from,true,100))
            assert(m.sighting(s,goal))
            assert(not m.choose(s,8,'a','bandit',3,from,false,100))
            assert(not m.choose(s,8,'a','bandit',3,from,true,10))
            assert(m.choose(s,8,'a','bandit',3,from,true,100)=='gar_smart_terrain_5_8')
            assert(m.assign(s,8,'a','bandit',3) and not m.assign(s,9,'b','bandit',3))
            assert(not m.choose(s,9,'b','bandit',3,from,true,100))
            assert(not m.choose(s,8,'different','bandit',3,from,true,100))
            s.now=s.now+12
            m.reconcile(s,false)
            assert(not s.hunt.trail and not s.hunt.squad)
        """)

    def test_actual_patrol_selector_and_recall(self):
        self.run_lua("""
            hunt()
            local dest='gar_smart_terrain_5_8'
            local pos={distance_to=function()return 0 end}
            local current={name=function()return from end,position=pos}
            local target={name=function()return dest end,position=pos,id=23,
                evaluate_prior=function()return 1 end,target_precondition=function()return true end}
            SIMBOARD={smarts={[22]={smrt=current}},smarts_by_names={[dest]=target},get_squad_target=noop}
            simulation_objects={available_by_id={[23]=true}}
            get_object_story_id=noop
            relation_registry={community_relation=function()return -1000 end}
            local q={id=7,player_id='bandit',common=true,current_action=1,current_target_id=22,
                position=pos,section_name=function()return 'bandit_sim_squad_veteran' end,
                squad_members=function()
                    local i=0
                    return function()i=i+1;if i<=3 then return {id=i} end end
                end}
            local d={}
            send('save_state',d)
            d.lz_credit.hunt.trail=dest;d.lz_credit.hunt.seen=h
            send('load_state',d)
            level.present=function()return true end
            level.get_start_time=noop
            local install
            RegisterScriptCallback=function(k,cb)if k=='actor_on_first_update' then install=cb end end
            lz_patrol.on_game_start()
            install()
            q.online=true
            assert(not SIMBOARD:get_squad_target(q))
            q.online=false
            assert(SIMBOARD:get_squad_target(q)==target)
            assert(f.view().hunt.squad==7)
            distance=2
            assert(f.confirm(f.offer('family',5,'cash')))
            assert(not SIMBOARD:get_squad_target(q))
        """)

    def test_one_claim_for_two_overdues(self):
        self.run_lua("""
            start()
            assert(f.confirm(f.offer('issue',6)))
            for hour=192,336,12 do h=hour;f.view() end
            assert(f.view().hunt.kind=='family')
            distance=2;assert(f.confirm(f.offer('family',5,'cash')))
            h=350
            assert(f.view().hunt.kind=='loan' and f.view().hunt.action=='negotiate')
        """)
