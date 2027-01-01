"""Use the player's actual MT registration scripts, with a stub VFS and no renderer."""
import argparse
from pathlib import Path
import random
import re
from lupa.luajit21 import LuaRuntime

import release35 as release
from summary_report import write

SURFACE="""
FS={FS_ListFiles=1,FS_RootOnly=2}
bit_or=bit.bor
function getFS()
    return {file_list_open_ex=function(_,root,mode,pattern)
        assert(root=="$game_scripts$" and mode==3 and pattern=="*.script")
        return {
            Size=function()return #names end,
            GetAt=function(_,i)
                return {NameShort=function()return names[i+1]..".script" end,Size=function()return 1 end}
            end
        }
    end}
end
pda={set_active_subdialog=function(id)return "native:"..id end}
CUITabControl={SetTabIcon=noop}
ActorMenu={get_pda_menu=function()return {RebuildTabs=function()rebuilt=rebuilt+1 end} end}
rebuilt=0
"""
CHECK="""
local function window(kind)
    return function()return {kind=kind,Refresh=noop,Select=noop} end
end
UILZArmory,UILZHome,UILZFinance=window("arms"),window("home"),window("cash")
local expected={st_lz_home_tab="home",st_lz_finance="cash",st_lz_armory="arms"}
local ids={}
local ui={}
function ui:AddTab(id,label,anchor)
    assert(expected[label] and not ids[id] and anchor=="eptTasks")
    ids[id]=expected[label]
    expected[label]=nil
end
ui.SetTabIcon=noop
pda_dynamic_tabs.build_extra_tabs(ui)
assert(not next(expected))
for id,key in pairs(ids) do
    assert(pda.set_active_subdialog(id).kind==key)
    assert(pda.set_active_subdialog(id).kind==key)
end
assert(pda.set_active_subdialog("eptTasks")=="native:eptTasks")
level.present=function()return true end
local extra=pda_dynamic_tabs.register("test",function()return 42 end)
assert(pda.set_active_subdialog(extra)==42 and pda_dynamic_tabs.unregister(extra))
assert(pda.set_active_subdialog(extra)=="native:"..extra and rebuilt==2)
local state={}
send("load_state",{})
send("save_state",state)
assert(state.living_zone and state.lz_ruck)
local events,calls=0,0
for k,t in pairs(hooks) do events=events+1;calls=calls+#t end
return events,calls
"""


def check(mt,diagnostics=False):
    code=release.scripts(release.verify(release.ARCHIVE))
    if diagnostics:
        import diagnostics35
        code[diagnostics35.SRC.stem]=diagnostics35.package()
    axr=(mt/'scripts/axr_main.script').read_bytes()
    start=re.search(rb'^function on_game_start\(\).*?^end\b',axr,re.S|re.M)[0]
    tabs=(mt/'scripts/pda_dynamic_tabs.script').read_bytes()
    declared=set(re.findall(rb'^\s*(\w+)\s*=\s*\{',axr,re.M))
    declared.update(re.findall(rb'^\s*AddScriptCallback\("(\w+)"\)',
                               (mt/'scripts/callbacks_gameobject.script').read_bytes(),re.M))
    declared={k.decode() for k in declared}
    baseline=None
    rows=[]
    for n in range(12):
        names=sorted(code)
        if n==1:
            names.reverse()
        elif n>1:
            random.Random(n).shuffle(names)
        vm=LuaRuntime(encoding="cp1251")
        vm.execute((release.TOOLS/'sandbox35.lua').read_bytes())
        vm.execute(SURFACE)
        g=vm.globals()
        if diagnostics:
            vm.execute('lines={};printf=function(s) table.insert(lines,s) end;time_global=function()return 100 end')
        g.names=vm.table_from(names)
        g.load_module('pda_dynamic_tabs',tabs)
        for k in names:
            g.load_module(k,code[k])
        g.load_module('axr_main',start)
        g.axr_main.on_game_start()
        events,calls=vm.execute(CHECK)
        if diagnostics:
            vm.execute("""local log=table.concat(lines,"|")
                assert(log:find("event=hooks") and not log:find("observer_error") and
                       not log:find("event=unavailable"),log)""")
        hooks={key:len(value) for key,value in g.hooks.items()}
        if hooks.keys()-declared:
            raise ValueError(f'Unsupported MT events: {sorted(hooks.keys()-declared)}')
        if baseline is None:
            baseline=hooks
        assert baseline==hooks and events>=38 and calls>=events
        rows.append([n+1,len(names),events,calls,3,'да'])
    assert all(r[1:]==rows[0][1:] for r in rows)
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mt',type=Path)
    opt=parser.parse_args()
    rows=check(opt.mt)
    observed=check(opt.mt,True)
    print("Observer MT load orders",len(observed),observed[0])
    write('startup35','Регистрация в скриптах MT',
          'Проверили прямой, обратный и десять перемешанных порядков загрузки скриптов из ZIP. Использованы функции из локальных axr_main и pda_dynamic_tabs.',
          ['Прогон','Файлы','События','Подписки','Вкладки','Штатные вкладки доступны'],rows,
          'Имитированы файловая система, окна, актёр и меню. В тесте открываются три обработчика, проверяется возврат к штатным разделам и сохранение данных. Для проверки отрисовки требуется клиент.')
