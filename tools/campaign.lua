-- Policy for paired, reproducible 42-day runs. No engine callbacks.
desk="esc_2_12_stalker_trader"
rounds="ammo_9x18_fmj"
local shop,source="local_counter","wholesale"
local side,post="csky","mar_smart_terrain_8_8"
local function round(n)return math.floor(n+.5) end
local function act(op,...)return lz_campaign.apply(run,run.seq,op,...) end
local function player()return run.world.industry.player end
-- Fixed initial forces and finite budgets. No recruitment during the run.
local function mobilize(s)
    local f=lz_factions
    for _,v in ipairs({
        {"val_smart_terrain_8_6","dolg","freedom",8},
        {"val_smart_terrain_9_6","killer","stalker",9},
        {"zat_sim_11","stalker","bandit",8},{"zat_sim_12","army","monolith",10},
        {"zat_sim_13","monolith","killer",9},{"zat_sim_27","greh","army",8},
        {"zat_sim_28","killer","dolg",10},{"zat_sim_29","isg","freedom",9},
        {"jup_b207","dolg","freedom",10},{"jup_b4","ecolog","greh",12},
        {"jup_b47","isg","army",11},{"jup_b202","ecolog","monolith",12},
        {"jup_sim_6","freedom","greh",9},{"jup_b204","bandit","stalker",9}
    }) do
        assert(lz_roads.access(v[1],v[2]) and lz_roads.access(v[1],v[3]))
        assert(f.add_post(s,v[1],"perimeter",v[2],v[4],0,{[v[2]]=true,[v[3]]=true}))
    end
    for side,team in pairs(s.teams) do
        local n=4-#team.units
        for j=1,n do assert(f.add_squad(s,"reserve_"..side..j,side,9-j)) end
        team.client=4*160000
        team.depot={ammo=56,meds=16}
        team.kitchen.stock=400
    end
    lz_strategy.enable(s)
end
function init(world,settings)
    restore({run=lz_campaign.new(world,settings.origin)})
    local c=run
    c.cfg=settings
    c.map=settings.area
    c.dispersion=1
    c.stored={}
    c.history={}
    c.base,c.gear,c.bankCost,c.line,c.jobsPaid=0,0,0,0,0
    c.borrowed,c.returned,c.alerts,c.hunts,c.short=0,0,0,0,0
    c.used,c.trips,c.emergency,c.peak=0,0,0,0
    c.partsBought,c.lost,c.refunds=0,0,0
    local market=world.market
    if settings.charisma then
        assert(lz_skills.valid(settings.charisma))
        market.charisma,c.cargo.charisma=settings.charisma,settings.charisma
    end
    lz_supply.add_shop(market,shop,c.map,100000)
    lz_supply.add_shop(market,source,"l01_escape",0)
    lz_supply.add_item(market,shop,rounds,settings.ammo,settings.ammo.target)
    lz_supply.add_item(market,source,rounds,settings.ammo,300)
    if settings.front then
        lz_roads.enable(world)
        local bypass="mar_smart_terrain_10_10"
        assert(lz_factions.add_post(world,bypass,"perimeter",side,1,0,
            {stalker=true,csky=true,ecolog=true}))
        lz_roads.connect(world,side,source,shop,rounds,post,settings.bypass and bypass or nil)
        for _,id in ipairs({"test_bandit","test_dolg","test_freedom","test_killer"}) do
            assert(lz_roads.enroll(world,id,3))
        end
        assert(lz_roads.enroll(world,"test_stalker",1))
        for _,id in ipairs({"test_army","test_monolith","test_greh"}) do
            assert(lz_roads.enroll(world,id,4))
        end
        for _,id in ipairs({"test_ecolog","test_isg"}) do assert(lz_roads.enroll(world,id,5)) end
        if settings.strategy then mobilize(world) end
        if settings.contracts or settings.allocate then lz_operations.enable(world,settings.allocate) end
        if settings.power then lz_depot.enable(world,post) end
    end
    assert(lz_traders.accepts(desk,"cash","RUB"))
end
local function ship()
    if run.world.roads then return end
    local m=run.world.market
    local q=lz_supply.plan(m,shop,rounds,{{source=source,open=true,freight=30,risk=10}})
    if q then
        local id=assert(lz_supply.reserve(m,source,shop,rounds,q.n,q.invoice))
        assert(lz_supply.route(m,id,"dispatch"))
        run.route=id
    end
end
local function undertake(c)
    local s,tag=c.world,c.cfg.origin
    local b=s.orders
    if not c.cfg.contracts or not b or b.active then return false end
    local best,value
    for _,q in ipairs(lz_operations.list(s,tag)) do
        if (not c.cfg.sector or lz_roads.points[q.post].map==c.cfg.sector)
            and (c.cfg.contracts~="convoy" or q.kind=="escort") then
            local score=q.reward
            if c.cfg.contracts=="priority" and q.urgent then score=score+20000 end
            if c.cfg.contracts=="intel" and q.kind=="scout" then score=score+20000 end
            if not best or score>value then best,value=q,score end
        end
    end
    return best and lz_operations.take(s,tag,best)
end
local function progress(c)
    local s=c.world
    local a=s.orders and s.orders.active
    if not a then return end
    if not a.ready then
        local k=a.started and a.dest or a.post
        lz_operations.act(s,c.cfg.origin,a.id,k)
    end
    if a.ready then assert(act("contract",a.id)==a.reward) end
end
local function advance(hour)
    local c=run
    local s=c.world
    local w=s.industry.enterprise.home
    local paid=w and w.paid or 0
    s.industry.link=not (hour>168 and hour<=336)
    -- Identical disruption schedule for paired runs: four ambush windows.
    if c.cfg.front=="raid" and hour>=168 and hour<=672 and hour%168==0 then
        lz_roads.battle(s,post)
    end
    s.industry.enterprise.sites.mar_smart_terrain_5_8.reserved=hour<=72
    assert(act("advance",hour,true))
    progress(c)
    if w then c.jobsPaid=c.jobsPaid+w.paid-paid end
    if c.route then
        assert(lz_supply.route(s.market,c.route,"arrive"))
        c.route=nil
    end
    for _,k in ipairs({"family","loan"}) do
        local msg,id=lz_collectors.notice(c.credit,k)
        if msg then
            assert(lz_collectors.delivered(c.credit,k,id,msg))
            c.alerts=c.alerts+1
        end
    end
    if hour%24==0 then
        local outside=lz_collectors.order(c.credit,false)
        if outside then
            c.hunts=c.hunts+1
            if c.home then assert(lz_collectors.order(c.credit,true).action=="wait_outside") end
        end
    end
end
local function expense(n)
    local paid=math.min(n,player().cash)
    if paid>0 then assert(act("expense",paid)) end
    run.short=run.short+n-paid
end
local function purchase(store)
    local c,u=run,player()
    local ticket=lz_core.ticket()
    local delta=act("stock",shop,rounds)
    if delta then
        assert(lz_core.settled(ticket,c.day-1,{buy=true,label=rounds,count=1,npc=shop},delta,-delta))
        u[rounds]=u[rounds]-1
        if store then table.insert(c.stored,rounds) end
    else
        local price=lz_supply.prices(c.world.market,shop,rounds)
        expense(math.ceil(1.25*price))
        c.emergency=c.emergency+1
    end
end
local function field(day,row)
    local c,u=run,player()
    local area=c.cfg.area
    local function price(k)return lz_market.regional(area,day-1,k) end
    local fixed=1850*price("mineral_water")+1850*price("bread")
    local variable=row.n*(400*price("medkit")+250*price("bandage")+200*price("antirad"))
    expense(round((fixed+variable)*c.cfg.cost))
    -- One retail unit per task. An armoured contact adds one if FMJ falls below the threshold.
    local armored=day%4==0
    local choices=lz_ammo.choices({rounds,rounds.."_bad"},{[rounds]=20},0)
    assert(#choices==1 and choices[1]==1)
    local units=row.n+((row.n>0 and armored and ammo_model.score(rounds,2)<20) and 1 or 0)
    for i=1,units do
        if #c.stored>0 then
            assert(table.remove(c.stored)==rounds)
            stock_box(1)
        elseif u.ammo>0 then u.ammo=u.ammo-1;c.used=c.used+1 else purchase() end
    end
    ship()
end
local function loot(day,row)
    local c=run
    local count=row.people+row.mutants+row.artifacts
    local take=pack(count)
    local method=c.cfg.sale
    local t=c.world.hour
    if take>0 then
        local value=round(row.loot*take/count*lz_market.regional(c.cfg.area,day-1,"mutant_part_flesh_eye"))
        local q={currency="RUB",item="loot_"..day,hour=t,eta=t+48,buyer=desk,squad="couriers",
            mode=method,here=value,there=round(value*1.6),insured=method~="instant" and c.cfg.insure}
        assert(act("consign",q))
    end
    for id=1,c.cargo.next_id-1 do
        local d=c.cargo.contracts[id]
        if d.status=="enroute" and t>=d.eta then
            local lost=c.cfg.days[tonumber(d.item:sub(6))].loss
            assert(act("resolve",id,d.revision,lost and "lost" or "deliver"))
            if lost then c.lost=c.lost+1 end
        elseif d.status=="lost" and d.cover>0 and t>=d.eta+24 then
            c.refunds=c.refunds+assert(act("resolve",id,d.revision,"claim"))
        end
    end
end
local function factory(day,n)
    local c,s,u=run,run.world,player()
    local d=s.industry
    if not c.home or c.cfg.house<2 or u.busy or u.cash<7500 or lz_credit.arrears(c.credit,"family")>0 then return end
    local e=d.enterprise
    local function command(op,k)
        local before=u.cash
        if not lz_industry.command(s,d.next_id,side,op,k) then return false end
        c.line=c.line+before-u.cash
        return true
    end
    local function buy(k)
        local q=lz_bazaar.quote(s,k,"buy")
        return q and command("deal",q)
    end
    if not e.market.member and not command("join") then return end
    local function need(k,n)
        while (u[k] or 0)<n do
            if not buy(k) then return false end
            if k=="parts" then c.partsBought=c.partsBought+1 end
        end
        return true
    end
    if not e.home then
        if u.cash<21000 or not need("parts",2) or not command("install",lz_home.sites[1].id) then return end
        c.installed=day
    end
    local w=e.home
    if s.facility then
        local a=s.facility
        local b=lz_depot.bin(s,w.id)
        if b.ammo>0 then assert(command("take",{id=w.id,item="ammo",n=b.ammo})) end
        if day==42 then return end
        if not w.power and not command("generator") then return end
        if w.power==0 and not command("fuel_order") then return end
        if not w.job and w.wear==6 then command("service_order") end
        if not w.job and w.level==1 and c.cfg.house==3 and u.cash>=18000 and need("parts",1) and need("binder",2) then
            assert(command("upgrade"))
        end
        if not a.collector and b.raw<4 and day<=40 then command("hire",w.id) end
        if not a.queue and day<=40 then
            command("queue",{item="ammo",n=math.min(3,41-day),contract=false})
        end
        return
    end
    if w.box.ammo>0 then assert(command("collect","ammo")) end
    if w.job then return end
    if c.cfg.house==3 and w.level==1 and u.cash>=18000 and need("parts",1) and need("binder",2) then
        assert(command("upgrade"))
    end
    if w.wear==6 and need("parts",1) then assert(command("maintain")) end
    if day==42 then return end
    if u.raw>=2 and w.wear<6 then
        if not command("contract","ammo") then assert(command("batch","ammo")) end
    elseif n<=4 and day<=40 and command("gather",post) then
        c.trips=c.trips+1
        if c.cfg.every and c.trips%c.cfg.every==0 then c.skip=true end
    end
end
local function house(day)
    local c,u=run,player()
    local cfg=c.cfg
    if lz_credit.arrears(c.credit,"family")>0 then return end
    if day>=2 and not c.coat and u.cash>=12500 then
        local amount=round(cfg.coat*lz_market.regional("l01_escape",day-1,"lz_cloth_border"))
        db.actor:give_money(-amount)
        c.external=c.external-amount
        c.gear=c.gear+amount
        c.coat=true
    end
    if day>=cfg.move and cfg.house>0 and not c.home and u.cash>=cfg.reserve+15500+cfg.pack then
        move_in(1)
        db.actor:give_money(-cfg.pack)
        c.external=c.external-cfg.pack
        c.base=c.base+cfg.pack
        c.moving=true
    end
end
local function settle(day)
    local c,b,u=run,run.credit,player()
    local f=b.family
    if day==14 and c.cfg.proof then
        assert(act("proof",f.origin=="stalker" and "archive" or "proof_"..f.origin))
    end
    if b.loan then
        local due=lz_credit.arrears(b,"loan")
        local pay=math.min(u.cash,due)
        if pay>0 then c.returned=c.returned-act("pay","loan",pay) end
    end
    -- Pay cumulative milestones and catch up as soon as cash arrives.
    local pay=math.min(u.cash,(lz_credit.arrears(b,"family")))
    if pay>0 then assert(act("pay","family",pay)) end
    local gap=lz_credit.arrears(b,"family")
    c.peak=math.max(c.peak,gap)
    if day==7 then
        c.limit=lz_credit.quote(b,40,30,100000)
        if c.cfg.loan and c.limit>0 then c.borrowed=assert(act("issue",math.min(c.limit,20000),40,30,100000)) end
    end
end

function begin_day(day)
    local c=run
    assert(c.world.hour==(day-1)*24 and not c.task)
    c.day=day
    c.map=c.cfg.area
    local row=c.cfg.days[day]
    if c.skip and row.n>1 then
        row.loot=round(row.loot*(row.n-1)/row.n)
        row.n=row.n-1
        table.remove(row.pay)
        c.skip=nil
    end
    local first=row.pay[1]
    if first then assert(act("accept",c.credit.jobs+1,first)) end
end
function finish_day()
    local c,s=run,run.world
    local day=c.day
    local row=c.cfg.days[day]
    local t=s.hour
    local later=c.cfg.contracts=="convoy" and #row.pay>1 and not s.orders.active
    for j,reward in ipairs(row.pay) do
        if j>1 and j==#row.pay and (later or undertake(c)) then break end
        local id=c.credit.jobs+1
        if j>1 then assert(act("accept",id,reward)) end
        assert(act("finish",id)==reward)
    end
    progress(c)
    if s.strategy then
        local mode=c.cfg.strategy
        local function issue(op)
            return lz_strategy.intervene(s,s.strategy.next_id,side,post,op,post)
        end
        if mode~="observe" and (day-1)%3==0 then
            assert(issue("report"))
            if mode=="rally" then issue(mode)
            elseif mode=="passage" or mode=="escrow" then
                local holder=s.teams[s.posts[post].owner]
                if issue("passage") and mode=="escrow" then
                    -- Counterfactual only. Freeze the same fee outside the holder's budget.
                    holder.cash=holder.cash-lz_strategy.fee
                    s.strategy.escrow=(s.strategy.escrow or 0)+lz_strategy.fee
                end
            end
        end
    elseif day==10 then assert(lz_factions.broker(s,side,"renegade","corridor",48,post)) end
    advance(t+6)
    loot(day,row)
    if c.home and #c.stored>0 then c.map=lz_home.sites[1].map end
    field(day,row)
    c.map=c.cfg.area
    if c.cfg.till and day==3 then check_till() end
    house(day)
    advance(t+12)
    if later then
        if undertake(c) then progress(c)
        else
            local id=c.credit.jobs+1
            local reward=row.pay[#row.pay]
            assert(act("accept",id,reward))
            assert(act("finish",id)==reward)
        end
    end
    if c.moving then
        furnish(1,"repair")
        furnish(1,"bed")
        furnish(1,"rack")
        c.moving=nil
        c.home=day
        if day<42 and s.market.shops[shop].goods[rounds].stock>0 then purchase(true) end
        stock_box(1)
    end
    if c.home then
        c.map=lz_home.sites[1].map
        if c.cfg.gear and day>=20 and (lz_core.delivery() or player().cash>12000) then fit_cover() end
        factory(day,row.n)
    end
    advance(t+18)
    advance(t+24)
    settle(day)
    local f=c.credit.family
    local u=player()
    local balance=u.cash+lz_core.balance("RUB")
    local expected=c.cfg.initial+c.awards+c.settled-c.expenses-c.base-c.gear-c.line+c.jobsPaid
        -f.paid+c.borrowed-c.returned-c.bankCost-(s.strategy and s.strategy.spent or 0)
    assert(balance==expected and u.cash>=0 and s.market.hour==c.credit.now and s.hour==24*day)
    c.history[day]={day=day,jobs=c.credit.jobs,awards=c.awards,loot=c.settled,expenses=c.expenses,
        base=c.base,gear=c.gear,line=c.line,work=c.jobsPaid,paid=f.paid,arrears=lz_credit.arrears(c.credit,"family"),
        funds=balance,owed=f.total-f.paid,home=c.home or 0,loan=c.borrowed-c.returned,used=c.used,
        owner=s.posts[post].owner,alerts=c.alerts,hunts=c.hunts,stock=s.market.shops[shop].goods[rounds].stock}
    if s.roads then
        local row=c.history[day]
        if s.strategy then
            local t=s.strategy
            row.scouts,row.support,row.attacks=t.scouts,t.arrivals,t.attacks
            row.spent,row.changes,row.guard=t.spent,0,lz_factions.staffed(s,post) and 1 or 0
            for _,p in pairs(s.posts) do row.changes=row.changes+p.changes end
        end
        if s.orders then
            row.done,row.failed,row.payout=s.orders.completed,s.orders.failed,s.orders.paid
            row.held=s.orders.escrow
        end
        row.price=lz_supply.prices(s.market,shop,rounds)
        row.closed=s.roads.closed
        row.fights=s.roads.fights
        row.batches=s.industry.enterprise.home and s.industry.enterprise.home.batches or 0
        row.visits=s.roads.visits
        row.arrivals=s.roads.arrivals
        row.surcharge=s.market.shops[shop].goods[rounds].disruption or 0
    end
end
