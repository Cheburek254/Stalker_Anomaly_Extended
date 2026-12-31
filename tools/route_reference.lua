-- Frozen dual-search oracle from 0.35.4. Loaded with the live topology in tests.
local function route(s,origin,h,roads,targets,limit)
    local queue={{origin}}
    local seen={[origin]=true}
    local i=1
    while queue[i] do
        local path=queue[i]
        i=i+1
        local k=path[#path]
        if targets[k] and not failed(s,k,h,roads) then return path end
        if #path<=limit then
            for _,next_id in ipairs(nodes[k].links) do
                if not seen[next_id] and not failed(s,next_id,h,roads) then
                    seen[next_id]=true
                    local t={}
                    for j,v in ipairs(path) do t[j]=v end
                    t[#t+1]=next_id
                    queue[#queue+1]=t
                end
            end
        end
    end
end
function original_reach(s,k,h,roads,storm,radio)
    local v={map=k,h=h,bank=false,external=false,zone=false,radio=radio or 0,reason="dark"}
    if not nodes[k] then return v end
    if storm then v.reason="storm";return v end
    local down=failed(s,k,h,roads)
    v.down=down
    v.until_hour=s.repairs[k] or 0
    if down and v.radio==0 then v.reason="down";return v end
    v.zone=true
    local reach=(weak[k] and 1 or 3)+v.radio
    v.bank_path=route(s,k,h,roads,banks,reach)
    v.path=route(s,k,h,roads,gateways,reach-1)
    v.bank,v.external=v.bank_path~=nil,v.path~=nil
    v.reason=v.bank and v.external and "full" or v.bank and "bank" or v.external and "external" or "zone"
    return v
end
