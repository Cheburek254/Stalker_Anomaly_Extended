-- Fixed hourly schedule. Only this offline fixture advances native needs.
return function(days,seed,policy)
    local h=lz_health
    local t=h.new(0,seed)
    local r={hours=0,fee=0,visits=0,gut=0,wound=0,fatigue=0,fallout=0}
    local rng=(seed+173)%2147483647
    local function draw()
        rng=rng*16807%2147483647
        return rng/2147483647
    end
    local last_id=0
    local med={gut="antiemetic",wound="antibio_sulfad",fallout="antirad"}
    local cost={gut=714,wound=982,fallout=1953}
    local charm={}
    local food,water=1,1
    for i,d in ipairs(days) do
        h.advance(t,(i-1)*1440)
        local pace=d.n
        local raw,wounded,late,hot,short=draw(),draw(),draw(),draw(),draw()
        local rush=short<pace*.065
        local hours=rush and 4 or 8
        local neglect=policy=="risk"
        if neglect then hours=4 end
        local distance=pace*900
        for n=1,d.mutants do h.learn(t,"harvest",4,n) end
        for n=1,d.artifacts do h.learn(t,"perception",5,n) end
        lz_skills.purchase(charm,i,"camp",5200)
        for hr=0,23 do
            h.advance(t,((i-1)*24+hr)*60)
            if hr==0 then h.sleep(t,hours,i>=8) end
            local awake=hr>=hours
            local working=awake and hr<hours+pace*2
            food=math.max(0,food-h.scale(t,"health","hunger",working and .046 or .024))
            water=math.max(0,water-h.scale(t,"health","thirst",working and .065 or .03))
            local rest=math.max(0,(hours==4 and .58 or 1)-math.max(0,hr-hours)*.033)
            local rad=hot<pace*.042 and hr>=11 and hr<13 and .4 or 0
            h.observe(t,food,water,rest,.8,rad,0,not awake and i>=8)
            if hr==9 and wounded<pace*.072 then
                h.trauma(t,true)
                if late> (neglect and .8 or .18) then h.consume(t,"bandage",0,0) end
            end
            if working then
                for m=1,15 do h.walk(t,distance/(pace*30),m==1,hr>=12,pace>=4) end
            end
            if hr==8 or hr==13 or hr==19 then
                local raw_meal=hr==13 and raw<(neglect and .55 or .025*pace)
                local amt=raw_meal and .497 or .217
                local drink=neglect and .22 or .426
                local f=h.consume(t,raw_meal and "mutant_part_boar_chop" or "bread",amt,0)
                local extra,bonus=h.consume(t,"mineral_water",.127,drink)
                food=math.min(1,food+amt+f+.127+extra)
                water=math.min(1,water+drink+bonus-(raw_meal and 0 or .016))
            end
            local a=t.ill
            if a and a.id~=last_id then
                r[a.kind]=r[a.kind]+1
                last_id=a.id
            end
            if a and t.now>=a.onset then
                r.hours=r.hours+1
                if not a.care and awake and not neglect then
                    if policy=="clinic" and hr>=18 then
                        local n=lz_skills.level(charm.xp)
                        local fee=h.fee(t,n)
                        if fee and h.doctor(t,n,fee) then
                            r.fee,r.visits=r.fee+fee,r.visits+1
                        end
                    elseif policy=="field" and med[a.kind] then
                        local _,_,used=h.consume(t,med[a.kind],0,0)
                        if used then r.fee=r.fee+cost[a.kind] end
                    end
                end
            end
        end
    end
    r.total=t.count
    r.endurance=lz_skills.rank(t.training,"endurance")
    r.metabolism=lz_skills.rank(t.training,"metabolism")
    r.harvest=lz_skills.rank(t.training,"harvest")
    return r
end
