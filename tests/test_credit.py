"""Deterministic tests with no game, network, disk saves or UI objects."""
from pathlib import Path
import unittest

from lupa.luajit21 import LuaRuntime

SCRIPTS = Path(__file__).resolve().parents[1] / 'mod/gamedata/scripts'

def model(*names):
    vm = LuaRuntime(encoding="cp1251")
    loader = vm.eval("""function(name,s)
        local env=setmetatable({},{__index=_G})
        _G[name]=env
        setfenv(assert(loadstring(s,name)),env)()
    end""")
    for name in names:
        loader(name,(SCRIPTS/(name+'.script')).read_bytes())
    return vm

class Credit(unittest.TestCase):
    def setUp(self):
        self.lua = model('lz_credit','lz_collectors')
        self.run_lua = self.lua.execute
        self.run_lua("""
            bank=lz_credit
            col=lz_collectors
            function apply(op,...) return bank.apply(s,s.next_id,op,...) end
            function at(hour,open) assert(apply("time",hour,open~=false)==0) end
            function start(amount)
                s=bank.new(amount)
                assert(apply("record","job",73075))
                assert(apply("record","job",100000))
                assert(apply("record","loot",16546))
                assert(apply("record","expense",66500))
                at(168)
                if amount then assert(apply("demand")) end
            end
            function deliver(kind,message)
                local name,id=col.notice(s,kind)
                assert(name==message)
                assert(col.delivered(s,kind,id,name))
                assert(not col.delivered(s,kind,id,name))
            end
            function copy(t)
                local r={}
                for k,v in pairs(t) do r[k]=type(v)=="table" and copy(v) or v end
                return r
            end
        """)

    def test_reference_cordon(self):
        self.run_lua("""
            start(480000)
            assert(bank.income(s)==114848)
            assert(bank.quote(s,30,0,500000)==11000)
            assert(bank.quote(s,72,41,500000)==34000)
            assert(bank.quote(s,30,0,10499)==10000)
            assert(apply("issue",11000,30,0,500000)==11000)
            assert(s.loan.total==11880 and s.loan.dues[1].target==5940)
            assert(bank.quote(s,30,0,500000)==0)
            assert(apply("pay","loan",11880,11880)==-11880 and not s.loan)
            start()
            assert(bank.quote(s,30,0,500000)==15000)
        """)

    def test_history_including_empty_weeks(self):
        self.run_lua("""
            s=bank.new()
            assert(not apply("demand"))
            assert(apply("record","job",100000))
            assert(bank.quote(s,100,100,900000)==0)
            assert(apply("record","job",100000))
            assert(bank.quote(s,100,100,900000)==5000)
            assert(not apply("record","loan",9999999))
            assert(not apply("record","insurance",9999999))
            assert(not apply("record","transfer",9999999))
            assert(apply("record","resale",40000,30000))
            at(168)
            assert(bank.income(s)==205000)
            assert(bank.quote(s,19,100,900000)==0)
            assert(bank.quote(s,100,100,900000)==750000)
            at(168*4)
            assert(bank.income(s)==51250)
            at(168*5)
            assert(bank.income(s)==0 and bank.quote(s,99,99,900000)==0)
        """)

    def test_all_family_starts_and_late_evidence(self):
        self.run_lua("""
            for _,amount in ipairs({360000,480000,600000,840000}) do
                start(amount)
                assert(not apply("demand"))
                at(168+7*24-1)
                assert(bank.arrears(s,"family")==0)
                at(168+7*24)
                assert(bank.arrears(s,"family")==amount/6)
                at(168+21*24)
                assert(bank.arrears(s,"family")==amount/2)
                at(168+42*24)
                assert(bank.arrears(s,"family")==amount)
                local id=s.next_id
                assert(not apply("pay","family",amount,amount-1))
                assert(apply("pay","family",amount,amount)==-amount)
                assert(not bank.apply(s,id,"pay","family",amount,amount))
                assert(apply("proof","archive")==amount/4)
                assert(not apply("proof","driver"))
                assert(bank.arrears(s,"family")==0)
            end
        """)

    def test_outage_and_partial_repayment(self):
        self.run_lua("""
            start(480000)
            at(335,false)
            at(500)
            assert(s.clock==335 and bank.arrears(s,"family")==0)
            assert(not apply("time",499,true))
            at(501)
            assert(bank.arrears(s,"family")==80000)
            assert(apply("pay","family",70000,70000)==-70000)
            assert(bank.arrears(s,"family")==10000)
            assert(bank.quote(s,90,90,500000)==0)
            assert(apply("proof","driver")==0 and s.family.total==360000)
            at(550,false)
            assert(not apply("pay","family",10000,10000))
        """)

    def test_bank_penalty_uses_only_unpaid_installments(self):
        self.run_lua("""
            start()
            assert(apply("issue",10000,30,0,50000))
            at(336+23)
            assert(s.loan.fine100==0)
            at(336+24)
            assert(s.loan.fine100==5400)
            assert(apply("pay","loan",4000,4000))
            at(336+48)
            assert(s.loan.fine100==6800)
            local snapshot=copy(s)
            at(504+24)
            local jump=s.loan.fine100
            assert(jump==20600)
            s=snapshot
            for i=385,528 do at(i) end
            assert(s.loan.fine100==jump)
            at(7000)
            assert(s.loan.fine100==200000 and bank.arrears(s,"loan")==6800)
            assert(apply("pay","loan",8800,8800) and not s.loan)
        """)

    def test_late_delivery_protects_player(self):
        self.run_lua("""
            start(480000)
            at(336+23)
            assert(not col.notice(s,"family"))
            at(336+24*10)
            assert(not col.order(s,false))
            deliver("family","reminder")
            assert(not col.order(s,false))
            deliver("family","final")
            at(336+24*12-1)
            assert(not col.order(s,false))
            at(336+24*12)
            assert(col.order(s,true).action=="wait_outside")
            assert(col.order(s,false).count==4)
            assert(apply("pay","family",70000,70000))
            assert(col.order(s,false).action=="negotiate")
            assert(apply("pay","family",10000,10000))
            assert(not col.order(s,false))
        """)

    def test_two_cases_one_dispatch_and_recall(self):
        self.run_lua("""
            start(480000)
            assert(apply("issue",10000,30,0,50000))
            for i,name in ipairs({"reminder","negotiation","final"}) do
                at(336+(2*i-1)*24)
                deliver("family",name)
                deliver("loan",name)
            end
            at(336+168)
            local order=col.order(s,false)
            assert(order.kind=="family" and order.id==col.order(s,false).id)
            assert(apply("pay","family",80000,80000))
            order=col.order(s,false)
            assert(order.kind=="loan" and order.amount==10800 and order.count==2)
            assert(apply("pay","loan",10800,10800))
            assert(not col.order(s,false))
        """)

    def test_strength_boundaries(self):
        self.run_lua("""
            for _,n in ipairs({15000,60000,150000}) do
                assert(col.strength(n+1)==col.strength(n)+1)
            end
            local fighters,scouts=col.strength(150001)
            assert(fighters==5 and scouts==2)
        """)

    def test_all_terms_and_clock_steps(self):
        self.run_lua("""
            for _,trust in ipairs({20,40,65,85}) do
                for _,fame in ipairs({0,25,50,75}) do
                    start()
                    local money,n=bank.quote(s,trust,fame,1000000)
                    assert(apply("issue",money,trust,fame,1000000)==money)
                    assert(#s.loan.dues==n and s.loan.dues[n].target==s.loan.total)
                    local start_state=copy(s)
                    local finish=168+168*n+36
                    at(finish)
                    local lump=s.loan.fine100
                    s=start_state
                    for hour=169,finish do at(hour) end
                    assert(s.loan.fine100==lump)
                end
            end
        """)
