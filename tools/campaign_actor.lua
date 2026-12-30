-- Small stand-ins for X-Ray handles. No money or item copies live here.
local function noop() end
local hooks={}
function RegisterScriptCallback(name,callback)
    assert(not hooks[name])
    hooks[name]=callback
end
printf=noop
actor_menu={set_msg=noop}
lz_fit_visual={sync=noop}
game={translate_string=tostring}
lz_core.on_game_start()
local pos={x=0,y=0,z=0}
function pos:distance_to(v) return 0 end
local actor={id=function()return 0 end,alive=function()return true end,position=function()return pos end}
db={actor=actor}
function get_story_object(id)
    if id==desk then return {alive=actor.alive,position=actor.position,relation=function()return 0 end} end
end
game_object={enemy=1}
function actor:money()return run.world.industry.player.cash end
function actor:give_money(n)
    local p=run.world.industry.player
    assert(p.cash+n>=0)
    p.cash=p.cash+n
end
function actor:item_in_slot()end
function lz_wallet.get_day()return math.floor(run.world.hour/24) end
level={present=function()return true end,name=function()return run.map end}
function SYS_GetParam(t,k,f) return uniform[k] and uniform[k][f] end
function se_save_var(id,_,k,v) run.parts=v end
function se_load_var(id,_,k) return run.parts end
function IsWeapon(o)return o==gun end
gun={id=function()return 11 end,section=function()return "wpn_ak74" end,
    parent=function()return actor end,cast_Weapon=function(self)return self end,
    GetZoomCamDispersion=function()return run.dispersion end,
    SetZoomCamDispersion=function(_,v)run.dispersion=v end}
function level.object_by_id(i)
    if i==11 then return gun end
    if i==12 and run.kit then
        return {id=function()return 12 end,section=function()return run.kit end,parent=gun.parent}
    end
end
alife_object=level.object_by_id
function actor:iterate_inventory(f)
    f(self,gun)
    if run.kit then f(self,level.object_by_id(12)) end
end
function alife_create(k)
    if run.kit then return false end
    run.kit=k
    return true
end
function alife_release(o)
    assert(o:id()==12 and run.kit==o:section())
    run.kit=nil
    return true
end
local box={id=function()return 20 end,section=function()return "inv_backpack" end,
    name=function()return "campaign_box" end,position=actor.position}
function box:iterate_inventory_box(f)
    for i,k in ipairs(run.stored) do
        f(self,{id=function()return i+100 end,section=function()return k end,
            weight=function()return .5 end,ammo_get_count=function()return 20 end})
    end
end
function IsAmmo(o)return o:section()==rounds end

function snapshot()
    local data={run=run}
    hooks.save_state(data)
    lz_home.save(data)
    return data
end
function restore(data)
    hooks.load_state(data)
    lz_home.load_state(data)
    run=data.run
end

function move_in(i)
    local h=lz_home
    local site=h.sites[i]
    run.map=site.map
    local anchor={position=pos}
    assert(h.start(i,lz_wallet.get_day()))
    assert(h.mark(i,run.map,{x=-2,y=0,z=-2},anchor,true))
    assert(h.mark(i,run.map,{x=2,y=0,z=2},anchor,false))
    assert(h.attach(i,run.map,pos,20,box:section(),box:name(),pos))
    assert(h.inspect(i,run.map,pos,run.world.hour,false))
end
function furnish(i,k)
    local t=run.world.hour
    if k=="repair" then assert(lz_home.inspect(i,run.map,pos,t,false)) end
    local price=assert(lz_home.quote(i,k,run.map,pos,t,box,false))
    assert(lz_home.purchase(i,k,run.map,pos,t,box,false,price,actor))
    run.external=run.external-price
    run.base=run.base+price
    if k=="repair" then
        assert(lz_campaign.apply(run,run.seq,"key",i))
        assert(lz_bench.at_base())
    end
end
function stock_box(i)
    assert(lz_home.scan(i,run.map,box,run.world.hour))
    assert(lz_home.get(i).report.total==#run.stored)
end
function fit_cover()
    local plan={top="lz_ak_cover"}
    if lz_core.delivery() then
        if lz_core.collect_fittings() then
            assert(lz_builds.install(gun,plan,"top"))
            assert(lz_bench.current(gun).top==plan.top)
        end
    elseif not run.parts then
        local q=lz_builds.quote(gun,plan)
        -- Deposit and purchase are distinct. Only the purchase is an expense.
        assert(lz_core.transfer(lz_core.ticket(),q.day,desk,"RUB",-q.total,0))
        q=lz_builds.quote(gun,plan)
        assert(lz_core.order_fittings(q,gun,plan))
        run.gear=run.gear+q.total
        run.external=run.external-q.total
    end
end
function check_till()
    local q=lz_cashier.offer("RUB",3,false)
    assert(lz_cashier.confirm(q) and not lz_cashier.confirm(q))
    for _,index in ipairs({1,4,5}) do
        for _,buy in ipairs({true,false}) do
            local fx=lz_wallet.offer(index,1,buy)
            assert(lz_core.exchange(fx.ticket,fx.day,fx.code,buy and 1 or -1,buy and -fx.rub or fx.rub))
        end
    end
    local out=lz_cashier.offer("RUB",2,true)
    assert(lz_cashier.confirm(out))
    run.bankCost=1000-lz_core.balance("RUB")-out.n+out.fee
    run.external=run.external-run.bankCost
end

function pack(n)
    local shape=lz_grid.shape("itm_backpack",false)
    local entries,proposal={},{}
    if run.coat then
        local top={id=1,sec="lz_cloth_border",w=2,h=2}
        entries[1]=top
        proposal.upper=top
    end
    for i=1,n do
        entries[#entries+1]={id=i+1,sec="loot",w=1,h=1}
    end
    local layers=lz_clothing.apply(shape,entries,proposal)
    local grid=lz_grid.build(shape,entries)
    if run.coat then assert(layers.bonus==1.5 and grid.blocks[1].z=="wear") end
    return n-grid.overflow
end
