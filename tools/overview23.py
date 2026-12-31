"""Build the standalone RU design reader from simulation CSV, Lua and localization."""
import csv
import json
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree as ET
import campaign as sim


def payload():
    skills=[row.split('|') for row in (sim.ROOT/'data/skills23.txt').read_text('utf8').splitlines()
            if row and not row.startswith('#')]
    assert len(skills)==60 and len({x[1] for x in skills})==60 and all(len(x)==6 for x in skills)
    xml=ET.parse(sim.ROOT/'mod/gamedata/configs/text/rus/st_lz_home.xml')
    labels={x.attrib['id'].removeprefix('st_lz_home_'):x.findtext('text') for x in xml.iter('string')}
    assert len(labels)==len(list(xml.iter('string')))
    vm=sim.engine()
    g=vm.globals()
    vm.execute('s={workshop=0,facility={bins={}},industry={player={cash=10000000},enterprise={keys={}}}}')
    perks={}
    entries=(sim.ROOT/'data/perks23.txt').read_text('utf8').splitlines()
    for line in entries:
        if not line or line.startswith('#'):
            continue
        key,name,source,options=line.split('|')
        effects=[]
        for part in options.split(';'):
            field,title=part.split('=')
            limit=g.lz_skills.percent(key,field,20)
            assert limit is not None,field
            effects.append([title,limit])
        perks[name]=dict(source=source,effects=effects)
    assert set(perks)=={x[1] for x in skills if x[2]=='Взять'}
    for _,name,choice,cap,field,tip in skills:
        if choice=='Взять':
            assert int(cap) in [v for k,v in perks[name]['effects']],name
    audit=sim.OUT/'charisma23.json'
    market=json.loads(audit.read_text('utf8')) if audit.exists() else None
    homes=[]
    for i in range(1,7):
        name=labels['title'+str(i)]
        key=g.lz_home.sites[i].id
        g.s.industry.enterprise['keys'][key]=True
        g.lz_depot.bin(g.s,key).raw=1000
        count,cap=g.lz_modules.limits_for(i)
        rows=[]
        for k in range(1,count+1):
            for level in range(1,cap+1):
                q=g.lz_modules.info(g.s,i,k)
                assert g.lz_modules.run(g.s,i,k,'build')
                r=g.lz_modules.info(g.s,i,k)
                feed=', '.join(f"{labels['prod_'+p]} × {v}" for p,v in sorted((r.input or {}).items()))
                rows.append(dict(name=labels['mod_'+r.name],level=level,raw=q.raw,fee=q.fee,
                                 dep=labels['mod_'+q.dep] if q.dep else '',feed=feed,price=r.cost,
                                 item=labels['prod_'+r.item] if r.item else '',hours=r.hours,n=r.n))
        homes.append(dict(name=name,count=count,cap=cap,rows=rows))
    with (sim.OUT/'orders23.csv').open(encoding='utf-8-sig') as file:
        rows=list(csv.DictReader(file,delimiter=';'))
    assert len(rows)==96
    groups=[]
    for key in dict.fromkeys((r['origin'],r['pace'],r['policy']) for r in rows):
        series=[r for r in rows if (r['origin'],r['pace'],r['policy'])==key]
        assert len(series)==3
        groups.append(dict(name=sim.ORIGINS[key[0]]['name'],pace=key[1],mode=key[2],
                           **{k:round(mean(int(r[k]) for r in series),1)
                              for k in ('done','failed','payout','funds','diff','owed')}))
    return dict(skills=skills,homes=homes,groups=groups,perks=perks,market=market)


def export():
    page=Path(__file__).with_suffix('.html').read_text('utf8')
    data=json.dumps(payload(),ensure_ascii=False).replace('<',r'\u003c')
    (sim.OUT/'orders23.html').write_text(page.replace('@@DATA@@',data),'utf8')


if __name__=='__main__':
    export()
