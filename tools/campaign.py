"""Run Living Zone without X-Ray. All output stays in build/."""
import argparse
import csv
import json
import random
from pathlib import Path
import economy
import enterprise_lab as enterprise
from enterprise_lab import lab, sim
from scenarios import STARTS
from economy import ROOT, OUT

TOOLS=ROOT/'tools'
MODULES=(*lab.MODULES,'lz_imports','lz_industry','lz_bazaar','lz_home_shop','lz_enterprise',
         'lz_credit','lz_debtor','lz_collectors','lz_cargo','lz_campaign','lz_core','lz_cashier',
         'lz_traders','lz_grid','lz_clothing','lz_home','lz_bench','lz_fittings','lz_builds','lz_ammo',
         'lz_roads','lz_depot','lz_strategy','lz_jobs','lz_operations','lz_modules','lz_skills','lz_health','lz_people','lz_network','lz_special_catalog','lz_orders','lz_consign','lz_exposure','lz_lending','lz_pursuit')
ORIGINS={r['id']:r for r in json.loads(STARTS.read_text('utf8'))}
PACES=(2,3,3.5,4,6)
SEEDS=(153,2026,4060)
INITIAL=10000
DAILY_FIELDS='day jobs awards loot expenses gear base home line work used loan paid owed arrears funds alerts hunts owner stock'.split()

def engine():
    vm=lab.engine(*MODULES)
    vm.globals().ammo_model=vm.execute((TOOLS/'ammo_preview.lua').read_bytes())
    for name in ('campaign_actor','campaign'):
        vm.execute((TOOLS/(name+'.lua')).read_bytes())
    cloth=economy.parse(ROOT/'mod/gamedata/configs/mod_system_lz_clothes.ltx')['lz_cloth_border']
    cloth['lz_bonus']=float(cloth['lz_bonus'])
    vm.globals().uniform=vm.table_from({'lz_cloth_border':cloth},recursive=True)
    return vm

def inputs(game):
    return enterprise.data(game),economy.reward_pools(game)

def schedule(pool,pace,seed,rest=False):
    # Independent random streams keep paired comparisons on the same loot and losses.
    rng=random.Random(seed)
    rewards=random.Random(seed+1)
    events=random.Random(seed+2)
    days=[]
    for day in range(1,43):
        n=3+day%2 if pace==3.5 else pace
        if rest and day%7==0:
            n=0
        # 147 jobs -> 126 searches, 168 mutants, 15 artifacts.
        jobs=sum(d['n'] for d in days)
        def units(goal):
            return round((jobs+n)*goal/147)-round(jobs*goal/147)
        people,mutants,artifacts=map(units,(126,168,15))
        loot=round((people*210+mutants*180+artifacts*2838)*rng.uniform(.8,1.2))
        days.append(dict(n=n,pay=[round(rewards.choice(pool)) for _ in range(n)],people=people,
                         mutants=mutants,artifacts=artifacts,loot=loot,loss=events.random()<.15))
    return days

def plain(t):
    if not hasattr(t,'items'):
        return t
    return {k:plain(v) for k,v in t.items()}

def settings(data,origin='stalker',pace=3.5,seed=153,**policy):
    (facts,*_),pools=data
    p=ORIGINS[origin]
    source=facts['profiles']['trade_stalker_sidorovich']
    pack=source['itm_backpack']
    coat=economy.parse(ROOT/'mod/gamedata/configs/mod_system_lz_clothes.ltx')['lz_cloth_border']
    cfg=dict(origin=origin,area=p['area'],pace=pace,seed=seed,initial=INITIAL,ammo=source[lab.ITEM],
             coat=round(int(coat['cost'])*source['bread']['ask']),pack=round(pack['base']*pack['ask']),
             days=schedule(pools[p['sample']],pace,seed,policy.get('rest',False)),cost=1,house=1,move=8,reserve=10000,
             gear=True,loan=False,proof=False,sale='instant',insure=False,till=False)
    cfg.update(policy)
    return cfg

def start(data,vm,cfg):
    world=enterprise.setup(vm,data[0],cfg['initial'],cfg['seed'])
    vm.globals().init(world,vm.table_from(cfg,recursive=True))
    return sim.balance(world)

def resume(vm):
    # Cross a real serialization boundary. Integer keys (including week 0) survive.
    import marshal
    saved=marshal.loads(marshal.dumps(plain(vm.globals().snapshot())))
    fresh=engine()
    fresh.globals().restore(fresh.table_from(saved,recursive=True))
    return fresh

def verify_front(s):
    # Each squad has at most one assignment, with a matching reverse link.
    assigned=set()
    for k,p in s.posts.items():
        assert k not in s.bases and p.access[p.owner]
        for unit in (p.guard,p.attacker,p.support,*(p.scouting or {}).values()):
            if unit:
                q=s.squads[unit]
                assert unit not in assigned and (q.post or q.mission)==k
                assigned.add(unit)
    for k,q in s.squads.items():
        assert bool(q.mission or q.post)==(k in assigned)
        assert sum(bool(x) for x in (q.mission,q.post,q.lane,q.patrolling,q.rescue))<=1
    for team in s.teams.values():
        assert min(team.cash,team.ammo,team.food,team.meds,team.depot.ammo,team.depot.meds)>=0

def run(data,vm=None,checkpoint=False,**options):
    vm=vm or engine()
    cfg=settings(data,**options)
    initial=start(data,vm,cfg)
    g=vm.globals()
    for day in range(1,43):
        g.begin_day(day)
        if checkpoint and day==21:
            vm=resume(vm)
            g=vm.globals()
        g.finish_day()
        if g.run.world.strategy:
            verify_front(g.run.world)
        if day%7==0:
            assert sim.balance(g.run.world)+g.lz_core.balance('RUB')==initial+g.run.external
    c=g.run
    s=c.world
    e=s.industry.enterprise
    f=c.credit.family
    w=e.home
    # Lua hash iteration order varies across processes. Keep CSV headers stable.
    fields=DAILY_FIELDS+('price closed fights batches visits arrivals surcharge'.split() if s.roads else [])
    if s.strategy:
        fields+='scouts support attacks spent changes guard'.split()
    if s.orders:
        fields+='done failed payout held'.split()
    history=[{k:c.history[d][k] for k in fields} for d in range(1,43)]
    net=c.awards+c.settled-c.expenses
    group=ORIGINS[cfg['origin']]
    result=dict(origin=group['id'],pace=cfg['pace'],seed=cfg['seed'],jobs=c.credit.jobs,
                awards=c.awards,loot=c.settled,expenses=c.expenses,net=net,total=f.total,
                share=round(100*f.total/net,2) if net>0 else None,paid=f.paid,owed=f.total-f.paid,
                peak=c.peak,alerts=c.alerts,hunts=c.hunts,gearcost=c.gear,bankCost=c.bankCost,
                home=c.home or 0,base=c.base,installed=c.installed or 0,line=c.line,work=c.jobsPaid,
                batches=w.batches if w else 0,upgrade=w.level if w else 0,trips=c.trips,used=c.used,
                funds=history[-1]['funds'],limit=c.limit,borrowed=c.borrowed,returned=c.returned,
                emergency=c.emergency,short=c.short,lost=c.lost,refunds=c.refunds,
                fees=c.fees,receivable=sum(x.later for x in c.cargo.contracts.values() if x.status=='enroute'),
                installed_part=bool(c.parts and c.parts.lz_ak_cover.active),
                stock=history[-1]['stock'],food=s.teams.csky.food,delivered=s.lanes.south.delivered,
                imported=sum(x.received for x in s.industry.plants.values()),
                production=sum(e.special.values()),owner=s.posts[lab.POST].owner)
    if s.roads:
        roads=s.roads
        result.update(visits=roads.visits,fights=roads.fights,blocked=roads.closed,
                      detours=roads.detours,returns=roads.returns,arrivals=roads.arrivals,
                      hire=s.facility.hire if s.facility else 0,
                      queue=s.facility.escrow if s.facility else 0)
    if s.strategy:
        t=s.strategy
        result.update(mode=cfg['strategy'],scouts=t.scouts,support=t.arrivals,assists=t.assists,
                      holds=t.holds,attacks=t.attacks,reports=t.reports,rallies=t.rallies,
                      passages=t.passages,spent=t.spent,changes=history[-1]['changes'],
                      gate_changes=s.posts[lab.POST].changes,posts=len(list(s.posts)),units=len(list(s.squads)),
                      held=sum(r['guard'] for r in history if r['owner']==lab.SIDE))
    if s.orders:
        b=s.orders
        assert b.paid==sum(x.amount for x in b.log.values()) or len(b.log)==32
        assert (b.active.reward if b.active else 0)==b.escrow
        result.update(policy=cfg.get('contracts') or 'normal',done=b.completed,failed=b.failed,payout=b.paid,pending=b.escrow)
        for k in ('scout','defend','capture','truce','evac','escort','sabotage'):
            result[k]=b.counts[k] or 0
    return result,history

VARIANTS={
    'rest':dict(rest=True),'prices':dict(cost=1.2),'proof':dict(proof=True),
    'loan':dict(loan=True),'advance':dict(sale='advance',insure=True),
    'wait':dict(sale='wait'),'insured':dict(sale='wait',insure=True),
    'early':dict(move=2),'bare':dict(house=0,gear=False),'room':dict(gear=False),
    'line':dict(house=2,gear=False),'upgrade':dict(house=3,gear=False),
    'slow':dict(house=3,gear=False,every=4),'detour':dict(house=3,gear=False,every=10),
    'full':dict(house=3,till=True,loan=True,sale='wait',insure=True),
}

def payback(home,line):
    # First day from which cumulative gain stays non-negative through the last day.
    start=next((i for i,r in enumerate(line) if r['line']),None)
    if start is None:
        return 0
    for i in range(len(line)-1,start-1,-1):
        if line[i]['funds']<home[i]['funds']:
            return i+2 if i+1<len(line) else 0
    return start+1

def experiments(data):
    vm=engine()
    rows=[]
    traces={}
    def add(case,**cfg):
        r,history=run(data,vm,**cfg)
        key=f"{case}-{r['origin']}-{r['pace']}-{r['seed']}"
        traces[key]=history
        rows.append(dict(key=key,case=case,**r,gain=0,payback=0))
        return rows[-1],history
    for seed in SEEDS:
        for origin in ORIGINS:
            for pace in PACES:
                add('main',origin=origin,pace=pace,seed=seed)
        homes={}
        for name,opts in VARIANTS.items():
            r,h=add(name,seed=seed,**opts)
            if name in ('line','upgrade','detour','slow'):
                r['gain']=r['funds']-homes['room'][-1]['funds']
                r['payback']=payback(homes['room'],h)
            homes[name]=h
        for pace in (3,4,6):
            _,room=add('room',seed=seed,pace=pace,gear=False)
            r,h=add('upgrade',seed=seed,pace=pace,gear=False,house=3)
            r['gain']=r['funds']-room[-1]['funds']
            r['payback']=payback(room,h)
    assert len(traces)==len(rows)
    return rows,traces

def write_csv(name,rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),delimiter=';')
        writer.writeheader()
        writer.writerows(rows)

def export(game):
    OUT.mkdir(exist_ok=True)
    data=inputs(game)
    rows,traces=experiments(data)
    write_csv('campaign20.csv',rows)
    write_csv('campaign20_days.csv',[dict(key=k,**r) for k,h in traces.items() for r in h])
    meta={k:dict(name=v['name'],pace=v['pace'],samples=len(data[1][v['sample']])) for k,v in ORIGINS.items()}
    overview=dict(rows=rows,origins=meta,seeds=SEEDS,paces=PACES)
    (OUT/'campaign20.json').write_text(json.dumps(overview,ensure_ascii=False),'utf8')
    render(overview,traces)
    print(len(rows),'runs,',sum(map(len,traces.values())),'days')
    return overview,traces

def render(overview,traces):
    # Keep only chart coordinates in the self-contained reader.
    chart={r['key']:[[d[k] for k in ('funds','owed','arrears')] for d in traces[r['key']]]
           for r in overview['rows'] if r['case']=='main'}
    page=(TOOLS/'campaign.html').read_text('utf8')
    data=json.dumps(dict(**overview,chart=chart),ensure_ascii=False,separators=(',',':'))
    (OUT/'campaign20.html').write_text(page.replace('@@DATA@@',data.replace('<',r'\u003c')),'utf8')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    export(parser.parse_args().game)
