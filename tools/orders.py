"""Reproduce the 0.23 local board comparisons, without running X-Ray."""
import argparse
from pathlib import Path
from statistics import mean
import campaign as sim

AREAS={'csky':'k00_marsh','dolg':'l04_darkvalley','bandit':'l04_darkvalley',
       'army':'jupiter','stalker':'l04_darkvalley'}


def export(game):
    data=sim.inputs(game)
    vm=sim.engine()
    rows=[]
    days=[]
    for tag,area in AREAS.items():
        for pace in sim.PACES if tag=='csky' else (3.5,):
            for seed in sim.SEEDS:
                for mode in (('normal','highest','priority','convoy') if tag=='csky' else ('normal','highest','priority')):
                    r,h=sim.run(data,vm,origin=tag,sector=area,pace=pace,seed=seed,
                                front='raid',bypass=True,house=3,power=True,gear=False,
                                strategy='observe',allocate=.20,contracts=None if mode=='normal' else mode)
                    key=f'{tag}-{mode}-{pace}-{seed}'
                    assert r['done']+r['failed']+bool(r['pending'])<=42
                    assert r['payout']+r['pending']<=128000
                    assert r['paid']+r['owed']==r['total']
                    if mode=='normal':
                        start=r['funds']
                    rows.append(dict(key=key,sector=area,diff=r['funds']-start,**r))
                    days.extend(dict(key=key,**d) for d in h)
    sim.OUT.mkdir(exist_ok=True)
    sim.write_csv('orders23.csv',rows)
    sim.write_csv('orders23_days.csv',days)
    print(len(rows),len(days))
    for tag in AREAS:
        x=[r for r in rows if r['origin']==tag and r['pace']==3.5 and r['policy']=='highest']
        print(tag,{k:round(mean(r[k] for r in x),1) for k in ('done','failed','diff','payout','owed')})
    print({k:sum(r[k] for r in rows) for k in ('scout','defend','capture','escort','evac','sabotage','truce')})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    export(parser.parse_args().game)
