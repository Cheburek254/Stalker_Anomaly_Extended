import os
from pathlib import Path
import unittest

import test_family
from lending33 import routes


class Lending(unittest.TestCase):
    def setUp(self):
        fixture = test_family.Family()
        fixture.setUp()
        self.run_lua = fixture.run_lua
        self.run_lua("""
            m=lz_lending
            function free()
                assert(f.confirm(f.offer('free')))
                assert(f.record("job",2500) and f.record("job",2000))
            end
        """)

    def test_limit_with_reputation_and_cashflow(self):
        self.run_lua("""
            free()
            assert(m.limits(f.view())==5000)
            f.record("loot",80000);f.record("expense",5000)
            h=168
            assert(lz_credit.income(f.view())==39500)
            assert(m.limits(f.view())==15000)
            db.actor.character_reputation=function()return -1000 end
            assert(m.limits(f.view())==0)
            db.actor.character_reputation=function()return 4000 end
            db.actor.character_rank=function()return 28000 end
            local limit,weeks,trust,fame=m.limits(f.view())
            assert(limit==329000 and weeks==12 and trust==100 and fame==100)
            h=840
            assert(m.limits(f.view())==0)
        """)

    def test_issue_debit_and_penalty(self):
        self.run_lua("""
            free()
            local q=f.offer('issue',6)
            net=false;assert(not f.confirm(q) and c.balance('RUB')==0)
            net=true
            assert(f.confirm(q) and not f.confirm(q))
            assert(c.balance('RUB')==5000 and m.remaining(f.view())==5400)
            assert(not f.offer('issue',1))
            h=192
            local left,fine=m.remaining(f.view())
            assert(left==5427 and fine==27)
            assert(f.confirm(f.offer('loan',5,'bank')))
            assert(c.balance('RUB')==2300)
            assert(f.confirm(f.offer('loan',6,'cash')))
            assert(db.actor.cash==597273 and not f.view().loan and f.view().repaid==1)
        """)

    def test_foreign_map_and_late_refund(self):
        self.run_lua("""
            start()
            assert(f.confirm(f.offer('family',6,'cash')))
            local d=55
            SIMBOARD={smarts_by_names={gar_smart_terrain_3_5={position={}}}}
            db.actor.position=function()return {distance_to=function()return d end} end
            net=false
            assert(not f.offer('scan'))
            level.name=function()return 'l02_garbage' end
            local q=f.offer('scan')
            d=56;assert(not f.confirm(q))
            d=45
            assert(f.confirm(q) and not f.offer('scan') and not f.offer('proof'))
            net=true
            local refund=f.offer('proof')
            assert(refund.amount==120000 and f.confirm(refund))
            assert(not f.confirm(refund) and not f.offer('proof') and c.balance("RUB")==120000)
            assert(f.view().family.total==360000 and f.view().family.paid==360000)
        """)

    def test_all_twelve_clues_and_no_cash_mint(self):
        self.run_lua("""
            for _,id in ipairs({'stalker','army','csky','ecolog','greh','isg','killer',
                'monolith','bandit','renegade','freedom','dolg'}) do
                send('load_state',{});side=id;start()
                local area,point=m.point(side)
                SIMBOARD={smarts_by_names={[point]={position={}}}}
                level.name=function()return area end
                db.actor.position=function()return {distance_to=function()return 1 end} end
                assert(f.confirm(f.offer('scan')))
                local d={};send('save_state',d);send('load_state',d)
                assert(f.confirm(f.offer('proof')) and not f.offer('proof'))
                local s=f.view()
                assert(s.family.total==s.family.original*.75 and c.balance('RUB')==0)
                assert(not c.journal().receipts[1])
            end
        """)

    def test_pda_and_cancellation(self):
        self.run_lua("""
            free()
            local w={Refresh=function(self,msg)lz_family_pda.draw(self,noop,noop,msg)end}
            local act=lz_pda.UILZFinance.Action
            act(w,14);act(w,8);act(w,10)
            assert(w.family.pending.op=='issue' and not f.view().loan)
            act(w,9);assert(not f.view().loan)
            act(w,10);act(w,10)
            assert(f.view().loan.principal==5000)
            act(w,8);act(w,10);act(w,10)
            assert(not f.view().loan)
        """)

    @unittest.skipUnless(os.getenv('LZ_GAME'), 'needs local scripts')
    def test_local_registry(self):
        rows = routes(Path(os.environ['LZ_GAME']))
        self.assertEqual(len(set(row[2] for row in rows)), 12)
