-- Minimal engine surface for archive tests. Cash and elapsed time are engine-owned.
function noop() end
printf=noop
function class(name) return function() _G[name]={} end end
hooks={}
function RegisterScriptCallback(name,callback)
    hooks[name]=hooks[name] or {}
    table.insert(hooks[name],callback)
end
function send(name,data)
    for _,fn in ipairs(hooks[name]) do fn(data) end
end
db={actor={cash=10000,money=function(p)return p.cash end,
    alive=function()return true end,id=function()return 0 end,
    give_money=function(p,n)assert(p.cash+n>=0);p.cash=p.cash+n end}}
local a=db.actor
a.position=noop
local npc={alive=a.alive,relation=function()return 0 end,
    position=function()return {distance_to=function()return 1 end} end}
function get_story_object(id)if id=="esc_2_12_stalker_trader" then return npc end end
game_object={enemy=1}
ui_inventory={UIInventory={UpdateCharacter=noop}}
pda_dynamic_tabs={register=function(caption)return caption end}
game={translate_string=tostring}
level={name=function()return "l01_escape" end,present=function()return false end}
function load_module(name,s)
    local env=setmetatable({},{__index=_G})
    _G[name]=env
    setfenv(assert(loadstring(s,name)),env)()
end

local function setup()
    f,c,v,b=lz_family,lz_core,lz_vitals,lz_base
    lz_shelter.hour=function()return hour end
    lz_wallet.get_day=function()return math.floor(hour/24) end
    get_actor_true_community=function()return side end
    local site={owned=true}
    lz_home.here=function()if indoors then return 1 end end
    lz_home.get=function(i)if i==1 and site then return site end end
    lz_shelter.box=function()return 77 end
    local function signal()
        if not blocked then c.flush(hour) end
        return {zone=not blocked,bank=not blocked,h=hour}
    end
    lz_comms.status,lz_comms.sync=signal,signal
    task={completed=3,fail=2}
    local tm={task_info={}}
    get_task_manager=function()return tm end
    game_statistics={increment_statistic=noop}
    load_var=noop;save_var=noop
    task_manager={get_task_manager=get_task_manager,task_callback=task_callback}
    function reward(n)
        local entry={give_reward=function()a:give_money(n) end}
        tm.task_info.job=entry
        task_manager.task_callback({get_id=function()return "job" end},task.completed)
        assert(entry.status=="completed")
    end
    local obj={section=function()return "af_medusa" end,condition=function()return 1 end,
        cost=function()return 7000 end,id=function()return 42 end,parent=function()return a end,
        cast_InventoryItem=function(self)return self end,IsQuestItem=function()return false end}
    IsItem=noop
    alife_object=noop
    a.iterate_ruck=function(_,fn)if item_ready then fn(nil,obj)end end
    level.object_by_id=function(id)if id==42 and item_ready then return obj end end
    alife_release=function(o)assert(o==obj);item_ready=false;return true end
    local first
    local original=RegisterScriptCallback
    RegisterScriptCallback=function(k,cb)if k=="actor_on_first_update" then first=cb end end
    f.on_game_start()
    RegisterScriptCallback=original
    first()
end

function boot(origin,seed,dump)
    math.randomseed(seed)
    side=origin
    send("load_state",dump or {})
    hour=dump and dump.hour or 0
    a.cash=dump and dump.cash or 10000
    setup()
    r=dump and dump.results or {jobs=0,loot=0,spent=0,unfunded=0,hunts=0,fees=0,expenses=0,cargo=0,water=0}
    if not dump then
        assert(f.confirm(f.offer("start")))
        v.state()
    end
end
function snapshot()
    local d={cash=a.cash,hour=hour,results=r}
    send("save_state",d)
    return d
end
local function trade(n)
    if n==0 then return end
    local cart={count=1,buy=n<0,npc=7,label=n<0 and "bandage" or "mutant_part_dog_tail"}
    a:give_money(n)
    assert(c.settled(c.ticket(),lz_wallet.get_day(),cart,n,-n))
end
local function balance()
    local s=f.view()
    local left=lz_lending.remaining(s)
    local pending=c.journal().held or {}
    local held=0
    for _,p in ipairs(pending) do held=held+p.n end
    local net=a.cash+c.balance("RUB")+held-left
    local expected=10000+r.jobs+r.loot+r.cargo-r.spent-r.fees-s.family.paid
    assert(net==expected,"balance "..net.." expected "..expected)
    assert(s.totals.job==r.jobs and s.totals.expense==r.spent+r.expenses,"credit expenses "..s.totals.expense.." expected "..(r.spent+r.expenses))
end
function step(day,x,expense,late)
    hour=(day-1)*24
    for _,amount in ipairs(x.pay) do
        reward(amount);r.jobs=r.jobs+amount
    end
    local sale=x.loot
    if day==20 then
        -- One additional insured item. The manifest is still open on day 21.
        item_ready=true
        local q=lz_shipments.offer(42,"advance",true)
        assert(q and lz_shipments.sign(q) and not lz_shipments.sign(q))
        r.cargo=r.cargo+q.now
        r.expenses=r.expenses+q.fee
    elseif day==22 then
        local q=lz_shipments.receipt(1)
        if q then
            assert(lz_shipments.collect(q) and not lz_shipments.collect(q))
            r.cargo=r.cargo+q.amount
        end
    elseif day==23 then
        local q=lz_shipments.receipt(1)
        if q then assert(lz_shipments.collect(q));r.cargo=r.cargo+q.amount end
        assert(#lz_shipments.board().log==1)
    end
    trade(sale);r.loot=r.loot+sale
    if day==1 then
        assert(f.confirm(f.offer("issue",6)))
        r.fees=400
        indoors=true
        assert(b.confirm(b.quote(1,1,1,"build")))
        assert(b.confirm(b.quote(1,1,1,"run")))
        indoors=nil
        r.fees=r.fees+4360
        r.expenses=r.expenses+4360
    elseif day==2 then
        indoors=true
        r.water=b.module_info(1,1).bin.water
        assert(r.water==1)
        indoors=nil
    elseif day==5 then
        blocked=true
        assert(lz_cashier.confirm(lz_cashier.offer("RUB",3,false)))
        assert(c.pending()==1)
    elseif day==6 then
        blocked=false
        lz_comms.sync();assert(c.pending()==0)
        assert(f.confirm(f.offer("loan",6,"bank")))
    end
    local spent=math.min(expense,a.cash)
    trade(-spent)
    r.unfunded=r.unfunded+expense-spent
    r.spent=r.spent+spent
    hour=day*24
    local s=f.view()
    if s.hunt then r.hunts=r.hunts+1 end
    if not late or day>=15 then
        local overdue=lz_credit.arrears(s,"family")
        if overdue>0 then
            local q=f.offer("family",5,"cash")
            if q then assert(f.confirm(q)) end
        end
    end
    lz_health.sleep(v.state(),7,false)
    balance()
end
function result()
    local s=f.view()
    r.remaining=s.family.total-s.family.paid
    r.tender=s.family.total
    r.paid=s.family.paid
    r.cash=a.cash+c.balance("RUB")
    r.warnings=#(s.mail or {})
    r.tasks=s.jobs
    r.credit=lz_credit.income(s)
    r.receipts=c.journal().next_id
    indoors=true
    assert(b.module_info(1,1).bin.water==r.water)
    return r
end
