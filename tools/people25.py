"""Code-only cohort. All economics and needs run in the packaged Lua."""
import csv
import json
from statistics import mean
from xml.etree import ElementTree
import campaign as sim

SIDES='stalker csky dolg freedom ecolog army killer bandit renegade monolith isg greh'.split()
MODES={'normal':'Обычный маршрут','cut':'Блокада','hot':'Боевые действия'}
SEEDS=(153,2026,4060)

def engine():
    vm=sim.engine()
    vm.eval("""function(name,s)
        local env=setmetatable({},{__index=_G})
        _G[name]=env
        setfenv(assert(loadstring(s,name)),env)()
    end""")('lz_dispatch',(sim.ROOT/'mod/gamedata/scripts/lz_dispatch.script').read_bytes())
    return vm.execute((sim.TOOLS/'population.lua').read_bytes())

def trials():
    run=engine()
    for mode in MODES:
        for side in SIDES:
            for seed in SEEDS:
                group,wages=run(side,seed,mode,seed==SEEDS[0])
                for i in range(1,9):
                    p=sim.plain(group[i])
                    history=p.pop('days')
                    days=[list(day[k] for k in range(1,11)) for _,day in sorted(history.items())]
                    yield dict(mode=mode,side=side,seed=seed,**p),days

def export():
    root=ElementTree.parse(sim.ROOT/'mod/gamedata/configs/text/rus/st_lz_home.xml')
    names={x.get('id')[11:]:x.findtext('text') for x in root.getroot() if x.get('id').startswith('st_lz_home_')}
    data=dict(modes=MODES,sides={s:names['side_'+s] for s in SIDES},
              labels={k[4:]:v for k,v in names.items() if k.startswith('pop_')},cases={},summary={})
    rows=[]
    for p,days in trials():
        if days:
            data['cases'].setdefault(p['mode'],{}).setdefault(p['side'],[]).append(dict(p,days=days))
        skills=p['skills']
        rows.append({k:v for k,v in p.items() if k!='skills'} | skills)
    for mode in MODES:
        group=[r for r in rows if r['mode']==mode]
        summary={k:round(mean(r[k] for r in group),2) for k in ('earned','spent','paid','cash','jobs','missed','helped','gear')}
        data['summary'][mode]=summary
        print(mode,len(group),summary)
    sim.OUT.mkdir(exist_ok=True)
    with (sim.OUT/'people25.csv').open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.DictWriter(f,fieldnames=rows[0],delimiter=';')
        out.writeheader()
        out.writerows(rows)
    template=(sim.TOOLS/'people25.html').read_text('utf8')
    (sim.OUT/'people25.html').write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':'))),'utf8')

if __name__=='__main__':
    export()
