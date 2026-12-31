import unittest

import test_runtime


class Consign(unittest.TestCase):
    def setUp(self):
        f = test_runtime.Runtime()
        f.setUp()
        self.run_lua = f.run_lua
        self.run_lua("""
            h=0
            lz_shelter.hour=function() return h end
            db.actor.id=function()return 0 end
            o={sec='af_medusa',quality=1,id=function()return 32 end,section=function(p)return p.sec end,
              condition=function(p)return p.quality end,parent=function()return db.actor end,
              cost=function()return 10000 end,cast_InventoryItem=function(p)return p end,
              IsQuestItem=function()return quest end}
            function IsItem()return false end
            function db.actor:iterate_ruck(fn) if not gone then fn(nil,o) end end
            function level.object_by_id(id) if id==32 then return o end end
            function alife_object() end
            function alife_release() gone=not failed;return gone end
            math.random=function()return roll or 99 end
            sh=lz_shipments
            function quote(mode,insured)
                local q,err=sh.offer(32,mode,insured or false)
                assert(q and not err,err)
                return q
            end
        """)

    def test_delivery_partial_collection_and_reload(self):
        self.run_lua("""
            t=quote("advance")
            assert(sh.sign(t) and gone and db.actor.cash==1000+t.now)
            assert(not sh.sign(t) and c.proceeds(0,14)==0)
            h=t.eta-1
            assert(not sh.receipt(1))
            h=t.eta
            sh.board()
            local old=sh.receipt(1)
            local dump={}
            send('save_state',dump);send('load_state',dump)
            assert(not sh.collect(old))
            local limit=lz_bank.available
            lz_bank.available=function()return 200 end
            local q=sh.receipt(1)
            assert(q.amount==200 and sh.collect(q) and not sh.collect(q))
            assert(c.proceeds(2,14)==t.now+200)
            lz_bank.available=limit
            assert(sh.collect(sh.receipt(1)))
            assert(not sh.receipt(1) and db.actor.cash==1000+t.net)
            assert(c.proceeds(2,14)==t.net and c.proceeds(16,14)==0)
        """)

    def test_coverage_is_not_a_sale(self):
        self.run_lua("""
            roll=0
            t=quote("wait",true)
            assert(sh.sign(t) and db.actor.cash==1000-t.fee)
            h=t.eta+23
            assert(sh.board().contracts[1].status=="lost" and not sh.receipt(1))
            h=h+1
            sh.board()
            assert(sh.collect(sh.receipt(1)))
            assert(db.actor.cash==1000+t.cover-t.fee and c.proceeds(3,14)==0)
            assert(not sh.receipt(1) and sh.board().log[1].result=='compensated')
        """)

    def test_failed_release_and_stale_price(self):
        self.run_lua("""
            failed=true
            local t=quote('instant')
            local ticket=c.ticket()
            assert(not sh.sign(t) and db.actor.cash==1000 and c.current(ticket))
            failed=false
            o.quality=.9
            assert(not sh.sign(t))
            local q=quote("instant")
            distance=6
            assert(not sh.sign(q))
            distance=2
            assert(sh.sign(q) and db.actor.cash==1000+q.now)
            assert(c.proceeds(0,14)==q.now and #sh.board().log==1)
        """)

    def test_forbidden_cargo(self):
        self.run_lua("""
            quest=true;assert(#sh.list()==0)
            quest=false;o.sec="af_medusa_af_aac";assert(#sh.list()==0)
            o.sec="meat_boar";assert(#sh.list()==0)
            o.sec="mutant_part_boar_leg";assert(#sh.list()==1)
            o.quality=.34;assert(#sh.list()==0)
            o.quality=.35;assert(quote('wait').eta==24)
        """)

    def test_blockade_and_capacity(self):
        self.run_lua("""
            local m=lz_consign
            local s=m.new()
            local q=quote('wait')
            for i=1,6 do
                q.seq,q.item=i,'m'..i
                assert(m.start(s,q,1000,99)==0)
            end
            assert(#m.open(s)==6 and not m.preview(s,{},{}))
            assert(m.update(s,1,q.eta,true)=='delay')
            assert(not m.update(s,1,q.eta+47,true))
            assert(m.update(s,1,q.eta+48,true)=='lost')
            assert(not s.contracts[1] and not s.reserved.m1)
            assert(m.update(s,2,q.eta+40,false)=='deliver')
            assert(not m.update(s,2,q.eta+50,true))
            assert(not m.pay(s,2,2,q.eta+41,q.later+.5))
        """)

    def test_pda_action_and_confirmation(self):
        self.run_lua("""
            ui_item={get_sec_name=tostring}
            local w={shipping=lz_shipping_pda.new()}
            function w:Refresh(msg)lz_shipping_pda.draw(self,noop,noop,msg)end
            w:Refresh()
            local act=lz_pda.UILZFinance.Action
            act(w,8);act(w,10)
            assert(w.shipping.pending and not gone)
            act(w,10);act(w,5)
            assert(gone and w.shipping.page==2 and w.shipping.count==1)
        """)
