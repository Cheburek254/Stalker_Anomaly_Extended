-- Append to the network module only in the offline test VM.
local function bits(set)
    local n=0
    for k in pairs(set) do n=n+2^(nodes[k].i-1) end
    return n
end
local function pack(p)
    local n=0
    for _,k in ipairs(p or {}) do n=n*64+nodes[k].i end
    return n
end
function graph()
    local lines={table.concat({#regions,#edges,bits(banks),bits(gateways),bits(weak)}," ")}
    for _,e in ipairs(edges) do lines[#lines+1]=e[1].." "..e[2] end
    return table.concat(lines,"\n").."\n"
end
function cases(first,last)
    local rows={}
    for hour=first,last do
        for scenario=0,1 do
            local s,roads,mask=new(),{},0
            local storm=scenario==1 and hour%49<2
            for i,k in ipairs(regions) do
                if scenario==1 then
                    if (hour+13*i)%23<5 then roads[k]=30 end
                    if (hour+7*i)%29<3 then s.repairs[k]=hour+1 end
                end
                if failed(s,k,hour,roads) then mask=mask+2^(i-1) end
            end
            for radio=0,3 do
                for i,k in ipairs(regions) do
                    local v=reach(s,k,hour,roads,storm,radio)
                    local old=original_reach(s,k,hour,roads,storm,radio)
                    local bank,gate=pack(v.bank_path),pack(v.path)
                    assert(v.zone==old.zone and v.reason==old.reason and v.bank==old.bank and v.external==old.external)
                    assert(bank==pack(old.bank_path) and gate==pack(old.path))
                    rows[#rows+1]=table.concat({i,radio,mask,storm and 1 or 0,v.zone and 1 or 0,bank,gate}," ")
                end
            end
        end
    end
    return table.concat(rows,"\n").."\n"
end
