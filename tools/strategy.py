"""Reproduce the 0.22 Marsh experiments from extracted Anomaly configs."""
import argparse
import json
from pathlib import Path
from statistics import mean
import campaign as sim

MODES=('observe','report','rally','passage')
FIELDS='blocked arrivals expenses funds spent changes held scouts support attacks assists holds gate_changes passages fights owed'.split()


def export(game):
    data=sim.inputs(game)
    vm=sim.engine()
    rows,days,summary=[],[],[]
    for pace in sim.PACES:
        for mode in MODES:
            group=[]
            for seed in sim.SEEDS:
                r,h=sim.run(data,vm,origin='csky',strategy=mode,seed=seed,pace=pace,
                            front='raid',bypass=True,house=3,power=True,gear=False)
                assert r['units']==48 and r['posts']==18 and r['paid']+r['owed']==r['total']
                key=f'{mode}-{pace}-{seed}'
                group.append(r)
                rows.append(dict(key=key,**r))
                days.extend(dict(key=key,**d) for d in h)
            summary.append(dict(pace=pace,mode=mode,**{
                k:round(mean(r[k] for r in group),1) for k in FIELDS}))
            if pace==3.5:
                print(summary[-1])
    control=[]
    for seed in sim.SEEDS:
        r,_=sim.run(data,vm,origin='csky',strategy='escrow',seed=seed,pace=3.5,
                    front='raid',bypass=True,house=3,power=True,gear=False)
        control.append(r)
    effect={k:round(mean(r[k] for r in control),1) for k in FIELDS}
    print('escrow',effect)
    sim.OUT.mkdir(exist_ok=True)
    sim.write_csv('strategy22_control.csv',control)
    sim.write_csv('strategy22.csv',rows)
    sim.write_csv('strategy22_days.csv',days)
    payload=dict(n=len(rows),control=effect,summary=summary,days=[
        [d['key'],d['day'],d['owner'],d['guard'],d['closed'],d['changes'],d['funds']]
        for d in days])
    page=Path(__file__).with_suffix('.html').read_text('utf8')
    (sim.OUT/'strategy22.html').write_text(page.replace('@@DATA@@',json.dumps(payload)),'utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    export(parser.parse_args().game)
