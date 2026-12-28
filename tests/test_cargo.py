import unittest

from test_credit import model

class Cargo(unittest.TestCase):
    def setUp(self):
        self.lua=model('lz_cargo','lz_credit','lz_collectors')
        self.run_lua=self.lua.execute
        self.run_lua("""
            a=lz_cargo
            s=a.new()
            q={item="artifact-1",buyer="lab",currency="RUB",hour=3,eta=48,squad="team-1",
               here=10000,there=16000,mode="advance",insured=true}
        """)

    def test_instant_and_reserved_manifest(self):
        self.run_lua("""
            q.mode="instant"
            assert(not a.sign(s,1,q,0))
            q.insured=false
            local cash,sale=a.sign(s,1,q,0)
            assert(cash==10000 and sale==cash)
            assert(not a.sign(s,1,q,0) and not a.sign(s,2,q,0))
            assert(not a.resolve(s,1,1,48,"deliver"))
        """)

    def test_advance_price_lock_and_duplicate_delivery(self):
        self.run_lua("""
            local now,sale=a.sign(s,1,q,0)
            assert(now==5200 and sale==0)
            q.there=1000000; q.currency="EUR"
            local d=s.contracts[1]
            assert(d.cover==4000 and d.fee==800 and d.currency=="RUB")
            assert(a.resolve(s,1,1,48,"delay")==0)
            assert(not a.resolve(s,1,2,100,"claim"))
            local rest,gross=a.resolve(s,1,2,101,"deliver")
            assert(rest==6000 and gross==12000 and now+rest==11200)
            assert(not a.resolve(s,1,2,101,"deliver"))
            assert(not a.resolve(s,1,3,101,"deliver"))
        """)

    def test_wait_with_loss_and_recovery(self):
        self.run_lua("""
            q.mode="wait"
            assert(not a.sign(s,1,q,1999))
            assert(a.sign(s,1,q,2000)==-2000)
            assert(a.resolve(s,1,1,26,"lost")==0)
            assert(not a.resolve(s,1,2,71,"claim"))
            local cash,sale=a.resolve(s,1,2,72,"claim")
            assert(cash==10000 and sale==0)
            assert(not a.resolve(s,1,3,73,"claim"))
            assert(a.resolve(s,1,3,74,"recover",0)==0)
            assert(s.contracts[1].owner=="insurer" and not a.sign(s,2,q,5000))
        """)

    def test_return_requires_advance_and_cancels_claim(self):
        self.run_lua("""
            assert(a.sign(s,1,q,0)==5200)
            assert(a.resolve(s,1,1,40,"lost"))
            assert(not a.resolve(s,1,2,41,"recover",5999))
            assert(a.resolve(s,1,2,41,"recover",6000)==-6000)
            assert(not a.resolve(s,1,3,75,"claim"))
            assert(s.contracts[1].owner=="player")
            q.hour=42
            assert(a.sign(s,2,q,0)==5200)
        """)

    def test_uninsured_and_invalid_routes(self):
        self.run_lua("""
            q.insured=false
            q.mode="wait"
            q.squad=nil
            assert(not a.sign(s,1,q,0))
            q.squad="team-1"
            assert(a.sign(s,1,q,0)==0)
            assert(not a.resolve(s,1,1,2,"deliver"))
            assert(a.resolve(s,1,1,32,"lost")==0)
            assert(not a.resolve(s,1,2,1000,"claim"))
            assert(not a.quote("advance",10000,5000,false))
        """)

    def test_recognized_once_on_delivery(self):
        self.run_lua("""
            local book=lz_credit.new()
            q.insured=false
            local advance,first=a.sign(s,1,q,0)
            assert(advance==6000 and first==0)
            assert(lz_credit.income(book)==0)
            local _,sale=a.resolve(s,1,1,48,"deliver")
            assert(lz_credit.apply(book,1,"record","loot",sale))
            assert(not lz_credit.apply(book,1,"record","loot",sale))
            assert(lz_credit.apply(book,2,"time",168,true))
            assert(lz_credit.income(book)==6000)
        """)

    def test_delivery_vs_deadline(self):
        self.run_lua("""
            for _,mode in ipairs({"instant","wait","advance"}) do
                local b=lz_credit.new(480000)
                local function step(op,...) return lz_credit.apply(b,b.next_id,op,...) end
                assert(step("record","job",35000) and step("record","job",35000))
                assert(step("demand") and step("time",160,true))
                local shipments=a.new()
                q.insured=false; q.mode=mode; q.hour=160; q.eta=170
                local cash=70000+a.sign(shipments,1,q,0)
                assert(step("pay","family",cash,cash)==-cash)
                assert(step("time",168,true))
                local gap=lz_credit.arrears(b,"family")
                if mode=="instant" then
                    assert(gap==0 and not b.cases.family)
                else
                    assert(gap==(mode=="wait" and 10000 or 4000))
                    assert(a.resolve(shipments,1,1,170,"delay"))
                    assert(step("time",192,true) and lz_collectors.notice(b,"family")=="reminder")
                    local rest=a.resolve(shipments,1,2,193,"deliver")
                    assert(step("time",193,true))
                    assert(step("pay","family",gap,rest)==-gap)
                    assert(not b.cases.family and not lz_collectors.order(b,false))
                    assert(rest-gap==(mode=="wait" and 3600 or 2000))
                end
            end
        """)
