"""Run 0.21 with the 0.20 control seeds, without starting X-Ray."""
import argparse
import json
from pathlib import Path
from statistics import mean
import campaign as sim

CASES={
    'patrol':dict(front='organic'),
    'attack':dict(front='raid'),
    'bypass':dict(front='raid',bypass=True),
    'workshop':dict(front='raid',bypass=True,power=True,house=3)
}

def export(game):
    data=sim.inputs(game)
    vm=sim.engine()
    rows=[]
    days=[]
    for seed in sim.SEEDS:
        for origin in sim.ORIGINS:
            for pace in sim.PACES:
                for name,opts in CASES.items():
                    if origin!='stalker' and name!='bypass':
                        continue
                    r,h=sim.run(data,vm,origin=origin,pace=pace,seed=seed,gear=False,**opts)
                    key=f'{name}-{origin}-{pace}-{seed}'
                    assert not r['short'] and r['paid']+r['owed']==r['total']
                    rows.append(dict(key=key,variant=name,**r))
                    days.extend(dict(key=key,**d) for d in h)
    sim.OUT.mkdir(exist_ok=True)
    sim.write_csv('front21.csv',rows)
    sim.write_csv('front21_days.csv',days)
    compact=[]
    for p in sim.PACES:
        for name in CASES:
            a=[r for r in rows if r['origin']=='stalker' and r['pace']==p and r['variant']==name]
            avg={k:round(mean(r[k] for r in a)) for k in ('blocked','visits','fights','detours','emergency',
                'arrivals','batches','expenses','line','funds','owed','hire','used','queue')}
            compact.append(dict(pace=p,variant=name,**avg))
            if p in (3.5,6):
                print(p,name,*[avg[k] for k in ('visits','fights','blocked','detours','emergency','expenses','funds','batches','line','hire','queue')])
    comparisons=[]
    for k,o in sim.ORIGINS.items():
        a=[r for r in rows if r['variant']=='bypass' and r['origin']==k and r['pace']==o['pace']]
        comparisons.append([o['name'],o['pace'],a[0]['total'],round(100*a[0]['total']/mean(r['net'] for r in a),1),
                            round(mean(r['funds'] for r in a))])
    print(len(rows),len(days),comparisons)
    payload=dict(n=len(rows),summary=compact,origins=comparisons)
    (sim.OUT/'front21.json').write_text(json.dumps(payload,ensure_ascii=False),'utf8')
    render(payload)

def render(payload):
    page=Path(__file__).with_suffix('.html').read_text('utf8')
    page=page.replace('@@DATA@@',json.dumps(payload,ensure_ascii=False).replace('<',r'\u003c'))
    (sim.OUT/'front21.html').write_text(page,'utf8')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    export(parser.parse_args().game)
