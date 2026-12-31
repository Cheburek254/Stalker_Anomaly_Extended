import json
import unittest

import test_family
from family32 import STARTS


class Contact(unittest.TestCase):
    def setUp(self):
        f = test_family.Family()
        f.setUp()
        self.run_lua = f.run_lua
        self.vm = f.vm
        self.run_lua("""
            story=lz_correspondence
            db.actor.position=npc.position
            function prepare(origin)
                local t=c.journal()
                t.receipts={};t.lots.RUB=0
                for _,k in ipairs({"USD","EUR","UAH"})do t.paper[k]=50000 end
                send("load_state",{living_zone=t})
                h=0;distance=2;net=false;side=origin
                db.actor.cash=1000000
                start()
                local face,code,map=lz_debtor.profile(side)
                local agent=story.agent(side)
                level.name=function()return map end
                get_story_object=function(id)if id==agent then return npc end end
                local loc,smart=lz_lending.point(side)
                SIMBOARD={smarts_by_names={[smart]={position={}}}}
                function pay()return f.offer("family",6,"contact",code)end
                return face,code,agent
            end
        """)

    def test_all_origins_contacts_offline_and_epilogues(self):
        for r in json.loads(STARTS.read_text('utf8')):
            self.vm.globals().origin=r['id']
            with self.subTest(origin=r['id']):
                self.run_lua("""
                    local face,code,id=prepare(origin)
                    assert(f.letter().stage==1 and story.accepts(origin,code))
                    local before=c.cash(code)
                    local q=pay()
                    assert(q and q.desk==id and not f.offer("issue",1,"contact"))
                    distance=11
                    assert(not f.confirm(q) and c.cash(code)==before)
                    distance=2
                    assert(f.confirm(q) and not f.confirm(q))
                    local sent=code=="RUB" and face or q.units
                    assert(c.cash(code)==before-sent and f.view().family.paid==face)
                    assert(f.letter().stage==2)
                    local bill=c.journal().receipts[1]
                    assert(bill.npc==id and bill.channel=="contact" and bill.delta==-face)
                    net=true
                    level.name=function()return lz_lending.point(origin)end
                    assert(f.confirm(f.offer("scan")))
                    assert(f.confirm(f.offer("proof")) and f.letter().stage==3)
                    assert(c.balance("RUB")==face/4 and not pay())
                    local d={};send("save_state",d);send("load_state",d)
                    assert(f.letter().stage==3 and f.view().family.total==face*3/4)
                """)

    def test_closed_channel_and_archived_letter(self):
        self.run_lua("""
            prepare("monolith")
            local v={map="l11_pripyat",zone=false,bank=false,external=false,h=0}
            lz_comms.status=function()return v end
            assert(lz_comms.send("family"))
            local m=lz_comms.mail()[1]
            assert(m.private and not m.sent and not lz_comms.offer("courier",m.id))
            v.zone=true;v.h=2
            lz_comms.sync()
            assert(f.confirm(pay()))
            v.h=10;lz_comms.sync()
            local d={};send("save_state",d);send("load_state",d)
            local copy=lz_comms.mail()[1]
            assert(copy.read_at==10 and not copy.gateway and copy.payload==m.payload)
            assert(copy.payload~=f.letter().text)
            v.h=24
            assert(lz_comms.send("family") and lz_comms.mail()[2].payload==f.letter().text)
        """)

    def test_cash_permission_and_hostility(self):
        self.run_lua("""
            prepare("killer")
            assert(not f.offer("family",2,"contact","RUB"))
            assert(not lz_cashier.nearby())
            local q=pay()
            npc.relation=function()return game_object.enemy end
            assert(not f.confirm(q) and f.view().family.paid==0)
            assert(not f.offer("grace","family","contact"))
        """)
