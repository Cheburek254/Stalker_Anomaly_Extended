-- Fixed routes and risk assumptions, no game objects. Real dispatch payroll.
return function(side,seed,scenario,record)
    local api=lz_people
    local s=api.new()
    local h,wages=0,0
    lz_shelter={hour=function()return h end}
    lz_dispatch.restore({})
    local function pay(id,n,at)
        if not lz_dispatch.wage(id,n,at) then return false end
        wages=wages+n
        return true
    end
    local out={}
    local squads={{},{}}
    for i=1,8 do
        local group=i<=4 and 1 or 2
        local p=api.enroll(s,i,side.."/"..seed.."/"..i,"npc"..i,side,group,({0,4000,8500,12500})[1+(i-1)%4],-6)
        table.insert(squads[group],p)
        out[i]={id=i,role=p.role,bold=p.bold,kind=p.kind,thrift=p.thrift,days={}}
    end
    for step=1,168 do
        h=(step-1)*6
        local day=math.ceil(step/4)
        local cut=scenario=="cut" and day>=12 and day<=25
        local hot=scenario=="hot" and day>=12 and day<=25
        for seq=1,2 do
            local j=(seq+step)%2+1
            local move=(step+j)%7==0
            local post=math.floor((step+j)/7)%2==0 and "north" or "south"
            local env={h=h,open=not cut,markup=cut and 30 or hot and 12 or 0,
                danger=hot and 88 or 12,busy=hot and (step+j)%4==0,wage=pay}
            if not move then env.post=post end
            api.shift(s,squads[j],env)
            if env.post and env.open and not env.busy then
                for _,p in ipairs(squads[j]) do
                    api.withdraw(p,h,function()return true end)
                end
            end
        end
        local m=assert(s.markets[side])
        local personal=0
        for i,p in ipairs(s.members) do
            assert(p.cash==p.earned-p.paid-p.spent and p.cash>=0)
            personal=personal+p.cash+p.paid
            if step%4==0 and record then
                table.insert(out[i].days,{p.cash,p.earned,p.spent,p.paid,p.food,p.water,p.energy,p.wound,p.gear,p.action})
            end
        end
        assert(m.till==m.inflow+m.sales-m.bought and m.till>=0)
        assert(m.till+personal==m.inflow+wages)
        assert(m.food>=0 and m.meds>=0 and m.parts>=0)
    end
    for i,p in ipairs(s.members) do
        local r=out[i]
        for _,k in ipairs({"jobs","rested","missed","helped","gear","paid","cash","earned","spent"}) do r[k]=p[k] end
        r.skills={}
        for _,k in ipairs(api.skills) do r.skills[k]=api.level_of(p,k) end
    end
    return out,wages
end
