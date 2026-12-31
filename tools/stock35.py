"""Audit watched SKUs against local game supplies and exercise the Lua price hook."""
import os
from pathlib import Path
import campaign
import economy
from scenarios import SCRIPTS
from summary_report import write

facts = economy.catalog(Path(os.environ['LZ_GAME']))
vm = campaign.engine()
vm.execute('function load_api(k,src) local t=setmetatable({},{__index=_G});_G[k]=t;setfenv(assert(loadstring(src)),t)() end')
for name in ('lz_payment','lz_stock'):
    vm.globals().load_api(name,(SCRIPTS/(name+'.script')).read_bytes())
g = vm.globals()
probe = vm.eval("""function(id,sec,str,n,h)
    get_object_story_id=function()return id end
    trade_manager={get_trade_profile=function()return 'base' end,
        get_trade_cfg=function()return {r_string_ex=function(_,tier,k) if sec==k then return str end end} end}
    lz_shelter={hour=function()return h end}
    local npc={id=function()return 7 end,iterate_inventory=function(self,fn)
        for i=1,n do fn(self,{section=function()return sec end}) end
    end}
    assert(lz_stock.visit(npc,{cfg='fixture'})==id)
    return lz_stock.factor(id,sec,2),lz_stock.factor(id,sec,1)
end""")
rows = []
keys = list(g.lz_stock.sections().values())
seen = set()
for trader in facts['traders']:
    data = facts['profiles'][trader['profile']]
    for key in keys:
        if key not in data:
            continue
        v = data[key]
        target = v['target']
        text = f"{v['rolls']}, {v['chance']}"
        assert g.lz_stock.target(text) == target
        def at(n,h):
            return probe(trader['id'],key,text,n,h)
        assert at(target,0) == (1,1)
        low = target//3
        first,bid = at(low,1)
        later,bid2 = at(low,25)
        ask,over = at(target*3,26)
        assert 1 <= first <= later <= 1.4 and ask == bid == bid2 == 1 and .819 < over < 1
        assert at(target,27) == (1,1)
        rows.append([trader['name'],trader['area'],key,target,low,f'+{first-1:.1%}',f'+{later-1:.1%}',f'{over-1:.0%}'])
        seen.add(key)
assert set(keys) == seen
write('stock35','Запасы торговцев',f'{len(rows)} сочетаний продавцов и товаров. Проверено {len(keys)} позиций по базовым поставкам Anomaly 1.5.3.',
      ['Торговец','Карта','Секция','Норма','Осталось','Сразу','Через сутки','Выкуп при тройном запасе'],rows,
      'Пример дефицита при остатке до трети нормы. В игре применяется текущая ступень поставщика. Указана только поправка от наличия. При восстановлении нормы обе цены возвращаются к исходным.')
print('stock',len(rows),'SKUs',len(seen),'merchants',len({r[0] for r in rows}))
