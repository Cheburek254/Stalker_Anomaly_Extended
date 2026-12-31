"""One visitor per day. Verify warehouse counts and cash in the archived adapters."""
from pathlib import Path
import os

import release35 as release
from summary_report import write

code=release.scripts(release.verify(release.ARCHIVE))
task=release.callback(Path(os.environ['LZ_GAME']))
vm=release.boot(code,task,'stalker',153)
run=vm.execute("""
    return function(site,seed,policy)
        hour=0
        math.randomseed(seed)
        send("load_state",{})
        local a=db.actor
        a.cash=100000
        lz_home.here=function()return site end
        lz_home.get=function()return {owned=true} end
        lz_patrol.status=function()return math.floor(hour/24)%11==9 and 30 or 0 end
        lz_comms.status=function()return {external=true,bank=true,zone=true}end
        local function cash()
            local w=snapshot().lz_production
            local d=w.industry
            local n=a.cash+d.player.cash+d.enterprise.market.cash+d.sellers
            for side,f in pairs(w.teams) do
                local c=d.plants[side]
                n=n+f.cash
                if c.ship then n=n+c.ship.escrow+c.ship.stake end
            end
            return n
        end
        b.supplier(site,1)
        local initial=cash()
        local function buy(op,k)
            local q=b.quote(site,1,k or 1,"supply_"..op)
            if q then assert(b.confirm(q) and not b.confirm(q));return true end
        end
        if not buy("join") then return end
        local purchased=0
        for day=1,42 do
            hour=(day-1)*24
            if day%3==1 then buy(policy) end
            if buy("buy",1+day%5) then purchased=purchased+1 end
            assert(initial==cash())
        end
        hour=1008
        b.supplier(site,1)
        local q=b.quote(site,1,nil,"claim")
        if q then assert(b.confirm(q)) end
        assert(initial==cash())
        local d=snapshot().lz_production.industry
        local c=d.plants[b.view(site,1).side]
        local n=0
        for _,k in ipairs(lz_supplier.goods) do n=n+d.enterprise.market.stock[k] end
        assert(n+purchased+c.kits==20+c.received)
        return {purchased,c.received,c.lost,c.returned,n,a.cash-100000}
    end
""")
rows=[]
for site in (1,2,3,6):
    for policy,label in [('official','Штаб'),('shadow','Контрабанда')]:
        trials=[run(site,seed,policy) for seed in range(1,21)]
        def avg(i):
            return round(sum(r[i] for r in trials)/len(trials),1)
        rows.append([site,label,*[avg(i) for i in range(1,7)]])
write('supplier35','Расходники и импорт',
      '160 прогонов архива по 42 дня. Покупаем один материал в сутки по кругу, раз в три дня запрашиваем поставку. Каждые 11 дней дорога закрыта на сутки. В таблице средние значения.',
      ['Дом №','Канал','Куплено','Доставлено','Потеряно','Возвращено','На рынке','Баланс игрока, Δ RUB'],rows,
      'Включены взнос за доступ, закупки и получение выручки. Грузы измерены в единицах материалов. Казна группировки, наличные игрока, резерв поставки, поставщики и рынок сверяются после каждого дня. Дома № 4 и 5 обслуживаются официально, вступление у них недоступно.')
