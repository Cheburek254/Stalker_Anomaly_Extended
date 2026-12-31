import unittest

import test_family


class ForeignDebt(unittest.TestCase):
    def setUp(self):
        f = test_family.Family()
        f.setUp()
        self.run_lua = f.run_lua
        self.run_lua("""
            function prepare(origin)
                local t=c.journal()
                t.receipts={};t.lots.RUB=0
                for _,k in ipairs({"USD","EUR","UAH"})do t.lots[k]=50000;t.paper[k]=50000 end
                send("load_state",{living_zone=t})
                h=0;side=origin;start()
            end
        """)

    def test_supported_origins_bank_rates_and_save(self):
        self.run_lua("""
            for k,code in pairs({killer="USD",isg="USD",bandit="USD",ecolog="EUR",csky="UAH",army="UAH"})do
                prepare(k)
                assert(not f.offer("family",1,"bank","BTC"))
                local first=f.offer("family",1,"bank",code)
                h=24;assert(not f.confirm(first))
                local q=f.offer("family",6,"bank",code)
                net=false;assert(not f.confirm(q));net=true
                assert(q.rate==lz_wallet.lot_value(code,1))
                assert(math.floor(q.units*q.rate)==q.amount+q.change)
                assert(q.change>=0 and q.change<q.rate)
                assert(f.confirm(q) and not f.confirm(q))
                local saved={};send("save_state",saved);send("load_state",saved)
                assert(c.balance(code)==50000-q.units and c.cash(code)==50000)
                assert(c.balance("RUB")==q.change)
                local r=c.journal().receipts[1]
                assert(r.tender==code and r.units==-q.units and r.change==q.change)
                assert(f.view().family.paid==q.amount and not f.offer("family",1,"bank",code))
            end
        """)

    def test_weekly_statement_prunes_and_reconciles(self):
        self.run_lua("""
            prepare("stalker")
            assert(c.transfer(c.ticket(),0,"esc_2_12_stalker_trader","USD",1,5))
            for _,kind in ipairs({"service","home","doctor","order"}) do f.cost(kind,100) end
            f.record("loot",5001)
            assert(f.confirm(f.offer("family",1,"cash")))
            local view=f.view()
            local lines={}
            lz_lending_pda.statement({},function(_,i,v)lines[i]=v end,noop,view,{week=0})
            assert(lines[10]:find("405") and lines[11]:find("14095"))
            h=168
            assert(lz_credit.income(f.view())==14095)
            local dump={};send("save_state",dump);send("load_state",dump)
            assert(f.view().detail[0].fees==5)
            h=168*5
            assert(not f.view().detail[0] and lz_credit.income(f.view())==0)
        """)

    def test_cash_desk_change_and_failure(self):
        self.run_lua("""
            local desk="esc_2_12_stalker_trader"
            prepare("ecolog")
            local offer,why=f.offer("family",1,"cash","EUR")
            assert(not offer and why=="currency")
            prepare("killer")
            local base=db.actor.cash
            net=false
            local q=f.offer("family",1,"cash","USD")
            local rub=lz_bank.available(desk,"RUB",0,false)
            local notes=lz_bank.available(desk,"USD",0,false)
            assert(q.change>0)
            local pay=db.actor.give_money
            db.actor.give_money=noop
            assert(not f.confirm(q) and c.cash("USD")==50000 and f.view().family.paid==0)
            db.actor.give_money=pay
            distance=5;assert(not f.confirm(q));distance=1
            q.units=q.units-1;assert(not f.confirm(q));q.units=q.units+1
            lz_bank.change(desk,"RUB",-rub)
            assert(not f.confirm(q))
            lz_bank.change(desk,"RUB",rub)
            assert(f.confirm(q))
            assert(c.cash("USD")==50000-q.units and db.actor.cash==base+q.change)
            assert(lz_bank.available(desk,"RUB",0,false)==rub-q.change)
            assert(lz_bank.available(desk,"USD",0,false)==notes+q.units)
            prepare("stalker");assert(not f.offer("family",1,"cash","USD"))
        """)
