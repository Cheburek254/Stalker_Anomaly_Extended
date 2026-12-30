import unittest
import test_front


class Modules(unittest.TestCase):
    def setUp(self):
        fixture=test_front.Front()
        fixture.setUp()
        fixture.depot()
        self.lua=fixture.lua
        self.lua("""
            mod=lz_modules
            u.cash=3000000
            function run(n,k,op)return mod.run(s,n,k,op)end
            function info(n,k)return mod.info(s,n,k)end
        """)

    def test_six_independent_homes_and_all_caps(self):
        self.lua("""
            local total=u.cash+s.workshop
            local caps={{3,1},{4,1},{5,2},{6,2},{8,3},{7,3}}
            for n,c in ipairs(caps) do
                local id=lz_home.sites[n].id
                if n>2 then
                    assert(not info(n,1))
                    lz_enterprise.key(s,id,true)
                end
                local bin=d.bin(s,id)
                bin.raw=100
                assert(not info(n,c[1]+1) and not run(n,2,"build"))
                for k=1,c[1] do
                    assert(info(n,k).level==0)
                    for j=1,c[2] do assert(run(n,k,"build")) end
                    assert(not run(n,k,"build") and info(n,k).level==c[2])
                end
            end
            assert(u.cash+s.workshop==total)
        """)

    def test_ingredients_queued_once_and_output_stays_local(self):
        self.lua("""
            assert(run(1,1,"build") and run(1,2,"build"))
            assert(not run(1,2,"run"))
            local cash=u.cash
            assert(run(1,1,"run") and not run(1,1,"run"))
            assert(not run(1,1,"build") and u.cash==cash-160)
            step(11);assert(b.water==0)
            step(12);step(12);assert(b.water==1 and d.bin(s,dest).water==0)
            assert(not run(1,2,"run") and b.water==1)
            b.raw=1
            assert(run(1,2,"run") and b.raw==0 and b.water==0)
            step(20);step(20);assert(b.food==2)
        """)

    def test_advanced_recipes_and_radio(self):
        self.lua("""
            local id=lz_home.sites[5].id
            lz_enterprise.key(s,id,true)
            local bin=d.bin(s,id)
            bin.raw=80
            for k=1,8 do
                for n=1,3 do assert(run(5,k,"build")) end
            end
            assert(d.freight(s,id,home,"ammo",1,false).eta==15)
            assert(cmd("hire",id) and a.collector.eta==6)
            assert(run(5,1,"run"))
            step(9)
            assert(bin.water==3 and run(5,4,"run") and run(5,6,"run"))
            step(22)
            assert(bin.herbs==4 and bin.ammo==4)
            assert(run(5,3,"run"))
            step(31)
            assert(run(5,7,"run") and run(5,1,"run") and run(5,4,"run"))
            step(45)
            assert(bin.antirad==3 and run(5,8,"run"))
            step(62);assert(bin.vodka==3)
        """)

    def test_pda_stale_purchase_save_and_withdraw(self):
        self.lua("""
            local t,here=0,1
            local saved={lz_homes={version=1,entries={}}}
            saved.lz_homes.entries[lz_home.sites[1].id]={owned=true,
                a={x=0,y=0,z=0},b={x=4,y=0,z=4},box={id=1,name="home"}}
            lz_home.load_state(saved)
            function lz_home.here()return here end
            lz_shelter={hour=function()return t end,box=function()return 77 end,tr=tostring}
            local cash=60000
            db.actor={money=function()return cash end,give_money=function(_,n)cash=cash+n end}
            local base=lz_base
            base.on_game_start()
            local w={index=1,modules={k=1},Refresh=noop}
            lz_modules_pda.draw(w,noop,noop)
            lz_modules_pda.action(w,6)
            local old=w.modules.ticket
            here=2
            assert(not base.confirm(old))
            here=1
            lz_modules_pda.action(w,15)
            assert(cash==55800 and not base.confirm(old))
            assert(base.confirm(base.quote(1,1,1,"run")))
            local saved={}
            hooks.save_state(saved);hooks.load_state(saved)
            t=12
            assert(base.view(1,6).box.water==1)
            function alife_create(k,o,attach)assert(k=="mineral_water" and o==77 and attach);return true end
            local ticket=base.quote(1,6,nil,"redeem")
            assert(base.confirm(ticket) and not base.confirm(ticket))
            assert(base.view(1,6).box.water==0)
        """)
