"""Repeatable six-hour comparisons on the same Anomaly 1.5.3 market."""
import argparse
import json
from pathlib import Path
import faction_lab as lab

MODES=('baseline','local','official','shadow','mixed')

def engine():
    return lab.engine(*lab.MODULES,'lz_imports','lz_industry')

def balance(s):
    d=s.industry
    e=d.enterprise
    job=e and e.home and e.home.job
    a=s.facility
    return (sum(f.cash+f.client+f.kitchen.till for f in s.teams.values())
        +(a.escrow+(a.ship.cover if a.ship else 0) if a else 0)
        +(e.market.cash if e else 0)+(job.escrow if job else 0)
        +(s.orders.escrow+sum(f.cash for f in s.orders.pool.values()) if s.orders else 0)
        +(s.strategy.escrow if s.strategy and s.strategy.escrow else 0)
        +s.workshop+sum(q.wallet for q in s.squads.values())
        +sum(shop.cash+sum(x.budget for x in shop.demand.values()) for shop in s.market.shops.values())
        +sum(route.escrow for route in s.market.routes.values())
        +d.sellers+d.player.cash+sum(c.ship.escrow+c.ship.stake for c in d.plants.values() if c.ship))

def run(vm,facts,world,mode,seed=40000,scarce=True):
    s=lab.setup(vm,facts,world,True,True,True)
    h,i=vm.globals().lz_factions,vm.globals().lz_industry
    d=i.enable(s,seed,5000,90)
    f=s.teams[lab.SIDE]
    p=s.posts[lab.POST]
    if scarce:
        f.raw=p.stock=2
    c=None
    if mode!='baseline':
        c=i.plant(s,lab.SIDE,lab.POST,mode)
        site=i.site(s,lab.POST,'raw',18,8 if scarce else 42,1)
    initial=balance(s)
    empty=guarded=0
    for hour in range(6,42*24+1,6):
        d.link=not (7*24<hour<=21*24)
        assert h.advance(s,hour)
        empty+=6*(f.ammo==0)
        guarded+=6*(p.owner==lab.SIDE and h.staffed(s,p.id))
        assert balance(s)==initial
        assert min(f.cash,f.food,f.ammo,f.meds,f.raw,d.foreign,p.stock)>=0
        if c:
            assert c.ordered==c.returned+c.received+c.lost+(c.ship.n if c.ship else 0)
            assert c.kits+c.used==c.received
            assert d.foreign+c.ordered-c.returned==90
            assert p.stock<=site.cap and site.left+site.extracted==(8 if scarce else 42)
    return dict(mode=mode,seed=seed,scarce=scarce,empty=empty,guarded=guarded,cash=f.cash,
                batches=c.batches if c else f.craft//300,
                received=c.received if c else 0,lost=c.lost if c else 0,
                returned=c.returned if c else 0,spent=d.sellers,
                missed=sum(q.missed for q in s.squads.values()))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('game',type=Path)
    game=parser.parse_args().game
    facts,world=lab.catalog(game),lab.read_world(game)
    vm=engine()
    rows=[run(vm,facts,world,m) for m in MODES]+[
        run(vm,facts,world,'mixed',scarce=False),run(vm,facts,world,'shadow',seed=1)]
    lab.OUT.mkdir(exist_ok=True)
    (lab.OUT/'industry_runs.json').write_text(json.dumps(rows,indent=2),'utf8')
    for row in rows:
        print(row)
    from industry_report import render
    render(vm,rows,lab.OUT/'industry.html')
