import unittest

import test_runtime


class Supplier(unittest.TestCase):
    def setUp(self):
        f = test_runtime.Runtime()
        f.setUp()
        self.run_lua = f.run_lua
        self.run_lua("""
            a=db.actor;a.cash=100000
            t,here,net,risk=0,1,true,0
            b=lz_base
            lz_home.here=function()return here end
            lz_home.get=function()return {owned=true} end
            lz_shelter.box=function()return 77 end
            lz_shelter.hour=function()return t end
            lz_patrol.status=function()return risk end
            lz_comms.status=function()return {external=net}end
            function snap()local d={};send("save_state",d);return d end
            function get(op,k)return b.quote(here,1,k or 1,"supply_"..op) end
            function act(op,k)
                local q=get(op,k)
                assert(q and b.confirm(q) and not b.confirm(q),op)
                return q.delta
            end
            function details(k)return b.supplier(here,k or 1)end
        """)

    def test_pda_membership_and_transactional_stock(self):
        self.run_lua("""
            local w={index=1,production={op=1,k=1},Refresh=function(self)
                lz_base_pda.draw(self,noop,noop)
            end}
            local function click(n)lz_base_pda.action(w,n)end
            click(7);click(4);click(15)
            assert(details().member and a.cash==98800)
            click(5);click(14);assert(details().own==0)
            local q=get("buy")
            here=2;assert(not b.confirm(q));here=1
            risk=30;assert(not b.confirm(q));risk=0
            local pay=a.give_money;a.give_money=noop
            assert(not b.confirm(q) and details().stock==4);a.give_money=pay
            local total=a.cash+details().till
            local loss=act("buy")+act("sell")
            assert(loss<0 and details().stock==4 and details().own==0)
            act("buy",2);act("buy",3)
            assert(details().wait==24 and not get("buy"))
            t=23;assert(not get("buy"))
            t=24;assert(details().wait==0 and details(3).own==1)
            assert(a.cash+details().till==total)
            local install=b.quote(1,1,nil,"install")
            assert(install.delta==-12560 and b.confirm(install))
            assert(details(3).own==0)
            assert(b.confirm(b.quote(1,1,nil,"generator")))
            act("buy",5)
            local fuel=b.quote(1,1,nil,"refuel")
            assert(fuel.delta==0 and b.confirm(fuel) and details(5).own==0)
            click(1);assert(not w.production.supply)
        """)

    def test_mainland_cut_returns_reserved_stock(self):
        self.run_lua("""
            here=5;assert(not get("join") and not get("shadow"))
            local q=get("official");net=false
            assert(not b.confirm(q) and details().foreign==120)
            net=true;act("official")
            assert(details().foreign==114 and details().eta==24)
            risk=30;t=24;assert(details().eta==0)
            t=48;assert(details().last=="returned" and details().foreign==120)
            risk=0;t=60;act("official")
            t=84;assert(details().last=="delivered" and details().foreign==114)
            local sum=0
            for i=1,5 do sum=sum+details(i).stock end
            assert(sum==26 and a.cash==100000)
        """)

    def test_investment_escrow_saves_once(self):
        self.run_lua("""
            act("join")
            local d=snap()
            for _,seed in ipairs({153,39541})do
                t=0;a.cash=100000;here=1
                d.lz_production.industry.seed=seed
                send("load_state",d)
                assert(act("shadow")==-3000 and details().foreign==116)
                here=2;assert(not get("shadow"))
                here=1
                local dump=snap();send("load_state",dump)
                t=11;assert(details().eta==1)
                t=12
                local v=details()
                local bank=b.quote(1,1,nil,"claim")
                if seed==153 then
                    assert(v.last=="lost" and not bank and v.retry==12)
                else
                    assert(v.last=="delivered" and bank.delta==5300)
                    assert(b.confirm(bank) and not b.confirm(bank) and a.cash==102300)
                end
                assert(not b.quote(1,1,nil,"claim"))
            end
        """)
