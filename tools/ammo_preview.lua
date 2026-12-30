-- Offline game-design model. No callbacks and no changes to Anomaly ammunition.
-- Entries: display label, power index, penetration index, scarcity (1..5).
-- Native entries are keyed by Anomaly ids. New entries use distinct preview ids.
local by_id, groups={},{}
local function add(family,key,name,power,pen,tier,native)
    assert(not by_id[key])
    local r={family=family,key=key,name=name,power=power,pen=pen,tier=tier,native=native}
    by_id[key]=r
    groups[family]=groups[family] or {}
    table.insert(groups[family],r)
end
local function series(family,rows)
    for _,v in ipairs(rows) do
        local key=v[1]
        local native=key:sub(1,1)~="+"
        key=native and ("ammo_"..key) or ("lz_"..family.."_"..key:sub(2))
        add(family,key,v[2],v[3],v[4],v[5],native)
    end
end
series("545",{
 {"5.45x39_fmj","PS",57,34,1},{"5.45x39_ep","PP",54,44,2},{"5.45x39_ap","BP",49,64,3},
 {"+hp","HP",78,10,1},{"+sp","SP",71,20,1},{"+prs","PRS",65,24,1},
 {"+us","US",56,30,2},{"+t","T",58,28,1},{"+fmj","FMJ",61,29,1},
 {"+bt","BT",51,54,3},{"+7n40","7N40",51,58,4},{"+bs","BS",46,78,4},
 {"+ppbs","PPBS / Igolnik",40,94,5}})
series("556",{
 {"5.56x45_fmj","FMJ / M193",58,32,1},{"5.56x45_ss190","M855",55,43,2},
 {"5.56x45_ap","M855A1",51,65,3},{"+hp","HP",78,9,1},{"+warm","Warmageddon",81,6,2},
 {"+255","Mk 255 Mod 0",69,20,2},{"+856","M856",57,34,2},
 {"+318","Mk 318 Mod 0",56,50,3},{"+856a","M856A1",53,56,3},
 {"+995","M995",45,81,4},{"+ssa","SSA AP",41,94,5}})
series("76239",{
 {"7.62x39_fmj","FMJ",66,36,1},{"7.62x39_ap","M43",61,53,2},
 {"+hp","HP",87,12,1},{"+sp","SP",79,22,1},{"+us","US",63,33,2},
 {"+t45","T-45M1",65,39,2},{"+pp","PP",60,62,3},
 {"+bp","BP",56,75,4},{"+mai","MAI AP",50,92,5}})
series("76251",{
 {"7.62x51_fmj","M80",78,58,2},{"7.62x51_ap","M61",63,88,4},
 {"+sp","TCW SP",92,28,2},{"+nosler","Ultra Nosler",98,17,2},
 {"+bcp","BCP FMJ",84,43,2},{"+m62","M62 Tracer",75,66,3},
 {"+a1","M80A1",71,73,4},{"+993","M993",60,97,5}})
series("76254",{
 {"7.62x54_7h1","7N1 / PS",80,59,2},{"7.62x54_ap","7N13 / PP",73,71,3},
 {"7.62x54_7h14","7N14",76,68,3},{"+hp","HP BT",100,21,2},
 {"+sp","SP BT",94,30,2},{"+fmj","FMJ",89,40,1},{"+lps","LPS",84,51,2},
 {"+t","T-46M",82,49,2},{"+bt","BT",74,75,4},{"+snb","SNB",69,87,4},
 {"+bs","BS",63,97,5}})
series("939",{
 {"9x39_pab9","SP-5",67,41,2},{"9x39_ap","SP-6",59,64,3},
 {"+fmj","FMJ",72,26,1},{"+spp","SPP",65,52,3},
 {"+pab9","PAB-9",58,70,4},{"+bp","BP",54,83,5}})
series("918",{
 {"9x18_fmj","FMJ",41,13,1},{"9x18_pmm","PMM",38,23,2},{"9x18_ap","RG028",36,28,2},
 {"+sp7","SP7",68,5,2},{"+sp8","SP8",62,7,2},{"+ppt","PPT",43,12,1},
 {"+pst","Pst",40,18,1},{"+bzt","BZhT",35,31,3},{"+pbm","PBM",33,43,4}})
series("919",{
 {"9x19_fmj","FMJ",47,18,1},{"9x19_pbp","JHP",64,10,1},{"9x19_ap","7N21",42,34,2},
 {"+pst","Pst",45,26,1},{"+gt","Green Tracer",48,21,2},
 {"+rip","RIP",79,3,3},{"+qm","QuakeMaker",73,7,2},{"+cci","Luger CCI",59,15,2},
 {"+ap63","AP 6.3",40,46,3},{"+pbp","PBP",37,60,4}})
series("45",{
 {"11.43x23_fmj","Match FMJ",56,28,1},{"11.43x23_hydro","Hydra-Shok",73,12,2},
 {"+laser","Lasermatch FMJ",59,20,2},{"+rip","RIP",90,5,3},{"+ap","AP",49,55,4}})
series("57",{
 {"5.7x28_ss190","SS190",42,49,3},{"5.7x28_ss195","SS195",57,20,1},
 {"+l191","L191",44,42,3},{"+sb","SB193",49,30,2},
 {"+197","SS197SR",52,24,2},{"+198","SS198LF",53,21,2},{"+r37","R37.F",72,5,2}})
series("76225",{
 {"7.62x25_p","P",48,16,1},{"7.62x25_ps","Pst",43,35,2},
 {"+pt","PT",46,22,1},{"+akbs","AKBS",54,15,2},{"+43","FMJ43",49,25,2},
 {"+lrn","LRN",61,9,1},{"+lrnpc","LRNPC",67,6,2}})
series("357",{
 {"357_hp_mag","HP",77,15,1},{"+sp","SP",69,23,2},{"+jhp","JHP",72,20,2},{"+fmj","FMJ",56,48,3}})
series("127",{
 {"12.7x55_fmj","STs-130",87,50,2},{"12.7x55_ap","STs-130 VPS",74,76,4},
 {"+a","PS12A",100,18,2},{"+ps","PS12",91,43,3},{"+b","PS12B",77,70,4}})
series("338",{
 {"magnum_300","FMJ",91,69,3},{"+tac","TAC-X",100,24,2},
 {"+ucw","UCW",94,52,3},{"+ap","AP",78,99,5}})
-- Power is for one game shot, not for each pellet.
series("g12",{
 {"12x70_buck","12/70 Buck",87,9,1},{"12x70_buck_self","12/70 Self",76,6,1},
 {"12x76_zhekan","12/76 Zhekan",84,32,2},{"12x76_dart","12/76 Dart",69,49,3},
 {"+mag","8.5 Magnum",99,10,2},{"+ex","6.5 Express",90,8,2},
 {"+fl","Flechette",68,51,3},{"+pir","Piranha",74,39,3},
 {"+po","Poleva-6u",78,40,2},{"+ap","AP-20",71,63,4}})
series("mauser",{{"7.92x33_fmj","Mauser",83,55,2},{"7.92x33_ap","PS",74,77,4}})
series("bull",{{"12x76_bull","Bull",95,52,3}})
series("belt",{{"pkm_100","PKM",74,52,2}})
for _,k in ipairs({"m209","vog-25","og-7b","gauss"}) do
    add("special","ammo_"..k,k,nil,nil,nil,true)
end

local function resolve(section)
    local base=section:gsub("_verybad$",""):gsub("_bad$","")
    return by_id[base],base
end
-- Extend only an existing exact ammo_class combination, retaining all original ids.
local function options(native)
    local group,allowed={},{}
    for _,sec in ipairs(native) do
        local r,base=resolve(sec)
        assert(r,"unknown section "..sec)
        allowed[base]=true
        group[r.family]=true
    end
    local extras={}
    if not group.belt and not group.bull and not group.special then
        for family in pairs(group) do
            if (family~="76254" or allowed["ammo_7.62x54_ap"]) and
                (family~="g12" or allowed.ammo_12x70_buck) then
                for _,r in ipairs(groups[family]) do
                    if not r.native then extras[#extras+1]=r end
                end
            end
        end
    end
    table.sort(extras,function(a,b) return a.key<b.key end)
    return extras
end
-- Reference classes. The game reads the exact armour of the struck bone.
local classes={{0,1,1},{.085,.88,.57},{.155,.84,.40},{.235,.82,.29},
               {.31,.80,.20},{.42,.74,.15},{.50,.70,.11}}
local function armor(ap,ba,scale,floor,condition)
    if ba<=0 then return 1 end
    ba=ba*condition
    if ap<=ba then return floor end
    return math.min(1,math.max(floor,(ap-ba)/(ap*scale)))
end
local function hide(ap,skin,floor)
    if skin<=0 or ap<=skin then return floor end
    return math.max(floor,1-skin/ap)
end
local function score(key,level)
    local r=resolve(key)
    local c=classes[level+1]
    if not r or not r.power or not c then return nil end
    local pass=armor(r.pen/100,c[1],c[2],c[3],1)
    return math.floor(r.power*pass+0.5)
end
return {profiles=by_id,options=options,score=score,resolve=resolve,armor=armor,hide=hide,classes=classes}
