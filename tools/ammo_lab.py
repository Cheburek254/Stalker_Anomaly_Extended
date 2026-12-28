"""Inspect local Anomaly sections and run the standalone Lua balance preview."""
import argparse
import json
from pathlib import Path
from lupa.luajit21 import LuaRuntime
from economy import OUT, parse, lookup

FAMILIES = {'545':'5,45×39','556':'5,56×45','76239':'7,62×39','76251':'7,62×51',
    '76254':'7,62×54R','939':'9×39','918':'9×18','919':'9×19','45':'.45 ACP',
    '57':'5,7×28','76225':'7,62×25','357':'.357 Magnum','127':'12,7×55',
    '338':'.338 Lapua Magnum','g12':'12-й калибр','mauser':'7,92×57',
    'bull':'12×76 Bull','belt':'ПКМ / ПКП','special':'Особые'}
EXCLUDED={'WP_BINOC','WP_KNIFE'}
def engine():
    vm=LuaRuntime(unpack_returned_tuples=True)
    return vm,vm.execute(Path(__file__).with_name('ammo_preview.lua').read_text('utf8'))

def scan(game):
    root=game/'configs/items/weapons'
    vm,model=engine()
    configs={}
    for path in sorted(root.glob('*.ltx')):
        configs.update(parse(path))
    def get(k,field):
        return lookup(configs,k,field)
    profiles={}
    for k,r in sorted(model.profiles.items()):
        row=dict(r.items())
        row['label']=FAMILIES[r.family]
        row['scores']=[model.score(k,level) for level in range(7)]
        if r.native:
            assert k in configs,k
            row['vanilla']={field:get(k,field) for field in ('k_hit','k_ap','cost','box_size')}
        profiles[k]=row
    def describe(raw):
        secs=list(dict.fromkeys(x.strip() for x in raw.split(',') if x.strip()))
        assert secs and all(k in configs for k in secs),secs
        extra=[r.key for r in model.options(vm.table_from(secs)).values()]
        base=list(dict.fromkeys(model.resolve(k)[1] for k in secs))
        return dict(original=secs,base=base,extra=sorted(extra))
    guns,upgrades,warnings={},{},{}
    for k in sorted(configs):
        if not get(k,'ammo_class') or not get(k,'hit_power'):
            continue
        if get(k,'class') in EXCLUDED or k in ('wpn_dynamo_hand','wpn_upd'):
            continue
        guns[k]=describe(get(k,'ammo_class'))
        grenades=[x.strip() for x in (get(k,'grenade_class') or '').split(',') if x.strip()]
        unknown=sorted(set(grenades)-configs.keys())
        if unknown:
            warnings[k]=unknown
        guns[k]['secondary']=[x for x in dict.fromkeys(grenades) if x in configs]
    for path in sorted((root/'upgrades').glob('*.ltx')):
        for k,r in parse(path).items():
            if r.get('ammo_class'):
                upgrades[k]=describe(r['ammo_class'])
    used={k for w in guns.values() for k in w['original']}
    return dict(guns=guns,upgrades=upgrades,profiles=profiles,warnings=warnings,
                counts=dict(weapons=len(guns),extended=sum(bool(w['extra']) for w in guns.values()),
                    native=len(used),base=sum(r['native'] for r in profiles.values()),
                    proposed=sum(not r['native'] for r in profiles.values()),
                    upgrades=len(upgrades),issues=len(warnings)))

def render(report):
    page=Path(__file__).with_name('ammo_template.html').read_text('utf8')
    data=json.dumps(report,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    return page.replace('/*DATA*/',data)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('game',type=Path)
    report=scan(cli.parse_args().game)
    print(report['counts'])
    OUT.mkdir(exist_ok=True)
    (OUT/'ammo_runs.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    (OUT/'ammo.html').write_text(render(report),'utf8')
