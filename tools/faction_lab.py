"""Local deterministic runs of the HQ model. Never opens Anomaly or MO2."""
import argparse
import json
from pathlib import Path
from economy import parse, catalog, OUT, ROOT
from scenarios import engine, populate

MODULES=('lz_world','lz_faction_profiles','lz_factions')
BASES={
    'stalker':'esc_smart_terrain_2_12','bandit':'val_smart_terrain_7_4',
    'csky':'mar_smart_terrain_base','renegade':'mar_smart_terrain_3_3',
    'dolg':'bar_dolg_general','freedom':'mil_smart_terrain_7_7',
    'army':'agr_smart_terrain_1_6','killer':'cit_killers',
    'monolith':'pri_monolith','ecolog':'yan_smart_terrain_6_4',
    'greh':'red_smart_terrain_3_2','isg':'pri_a17'
}
POST='mar_smart_terrain_8_8'
SOURCE='esc_2_12_stalker_trader'
DEST='mar_base_owl_stalker_trader'
ITEM='ammo_9x18_fmj'
SIDE='csky'
RIVAL='renegade'

def read_world(game):
    config=game/'configs'
    terrain=parse(config/'misc/simulation_objects_props.ltx')
    relations=config/'creatures/game_relations.ltx'
    content=relations.read_text('cp1251',errors='replace')
    head=content.split('\n[communities_relations]\n')[1].strip().splitlines()[0]
    cols=[s.strip() for s in head.split('|')[1:] if s.strip()]
    matrix=parse(relations)['communities_relations']
    standings={}
    for side,base in BASES.items():
        assert base in terrain and side in matrix and side in cols,(side,base)
        scores=[int(x.strip()) for x in matrix[side].split(',') if x.strip()]
        standings[side]={other:scores[cols.index(other)] for other in BASES}
    post=terrain[POST]
    assert post['_parents']==['default_resource'] and post['sim_avail']=='true'
    access={k:True for k in BASES if post.get(k)=='1'}
    assert access[SIDE] and access[RIVAL]
    return standings,access

def setup(vm,facts,world,kitchens=True,stress=False,per_squad=False,rate=80000):
    matrix,access=world
    supply=populate(vm,facts)
    api=vm.globals().lz_factions
    state=api.new(supply)
    roster=[('research',SIDE,9),('couriers',SIDE,4),('boatmen',RIVAL,5)]
    if stress:
        roster.extend(('test_'+side,side,5) for side in BASES)
    for side,base in BASES.items():
        count=sum(1 for _,tag,_ in roster if tag==side)
        api.add_team(state,side,base,rate*(count if per_squad else 1))
        if kitchens:
            assert api.kitchen(state,side,300,450)
    for a in BASES:
        for b in BASES:
            if a<b:
                api.hostile(state,a,b,min(matrix[a][b],matrix[b][a])<=-1000)
    assert api.add_post(state,POST,'perimeter',RIVAL,7,18,vm.table_from(access))
    for unit in roster:
        api.add_squad(state,*unit)
    api.lane(state,'south',SIDE,POST,SOURCE,DEST,ITEM,30,10)
    api.supplier(state,SIDE,DEST,ITEM,'ammo')
    assert vm.globals().lz_supply.demand(supply,DEST,ITEM,1,2600)
    return state

def run(vm,facts,world,mode,hours=72):
    state=setup(vm,facts,world)
    api=vm.globals().lz_factions
    stock=vm.globals().lz_supply
    f=state.teams[SIDE]
    if mode=='poor':
        f.cash=f.reserve-7000
        f.client=0
    elif mode in ('truce','corridor'):
        assert api.broker(state,SIDE,RIVAL,mode,48,POST)
    elif mode!='conflict':
        raise ValueError(mode)
    rows=[]
    for hour in range(0,hours+1,6):
        assert api.advance(state,hour)
        shop=state.market.shops[DEST]
        g=shop.goods[ITEM]
        rows.append(dict(hour=hour,cash=f.cash,food=f.food,ammo=f.ammo,owner=state.posts[POST].owner,
                         opened=api.passable(state,SIDE,POST),stock=g.stock,incoming=g.incoming,
                         delivered=state.lanes.south.delivered,
                         price=stock.prices(state.market,DEST,ITEM)[0] if g.stock else None,
                         scout=state.squads.research.action,escort=state.squads.couriers.action,
                         rival=state.squads.boatmen.action))
    return rows

def stress_test(vm,facts,world,kitchens,per_squad,rate=80000):
    s=setup(vm,facts,world,kitchens,True,per_squad,rate)
    def money():
        return (sum(f.cash+f.client+(f.kitchen.till if f.kitchen else 0) for f in s.teams.values())
                +s.workshop+sum(q.wallet for q in s.squads.values())
                +sum(shop.cash+sum(d.budget for d in shop.demand.values()) for shop in s.market.shops.values())
                +sum(route.escrow for route in s.market.routes.values()))
    initial=money()
    result=dict(fund=sum(f.client for f in s.teams.values()),days=[])
    for day in (7,21,42):
        assert vm.globals().lz_factions.advance(s,24*day)
        assert money()==initial
        result['days'].append(dict(day=day,hungry=sum(not q.fed for q in s.squads.values()),
            missed=sum(q.missed for q in s.squads.values()),cash=s.teams[SIDE].cash,
            ammo=s.teams[SIDE].ammo))
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('game',type=Path)
    args=parser.parse_args()
    facts=catalog(args.game)
    world=read_world(args.game)
    vm=engine(*MODULES)
    samples={m:run(vm,facts,world,m) for m in ['conflict','truce','corridor','poor']}
    stress=[stress_test(vm,facts,world,*case) for case in
            [(False,False),(True,False),(True,True,64000),(True,True,80000)]]
    OUT.mkdir(exist_ok=True)
    (OUT/'faction_runs.json').write_text(json.dumps(samples,indent=2),'utf8')
    (OUT/'faction_stress.json').write_text(json.dumps(stress,indent=2),'utf8')
    from faction_report import render
    render(vm,samples,stress)
    for m,rows in samples.items():
        print(m)
        for r in rows[:6]:
            print(*(r[k] for k in ['hour','owner','cash','price','stock','delivered','scout','escort','rival']))
