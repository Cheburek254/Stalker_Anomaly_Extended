"""Deterministic offline experiment. Reads extracted game configs only."""
import argparse
import json
import re
from pathlib import Path
import industry_lab as sim
from industry_lab import lab

PUMP='mar_smart_terrain_5_8'
YARD='gar_smart_terrain_3_7'
GAS='val_smart_terrain_9_4'
MILL='jup_b200'
HOME='mar_smart_terrain_4_5'
SITES={PUMP:('default_base','csky'),YARD:('default_resource','stalker'),
       GAS:('default_territory','bandit'),MILL:('default_base','dolg')}

def engine():
    return lab.engine(*lab.MODULES,'lz_imports','lz_industry','lz_bazaar','lz_home_shop','lz_enterprise')

def data(game):
    terrain=lab.parse(game/'configs/misc/simulation_objects_props.ltx')
    xml=(game/'configs/text/rus/st_smart_names.xml').read_text('cp1251')
    names={}
    access={}
    for key,(kind,side) in SITES.items():
        row=terrain[key]
        assert row['_parents']==[kind] and row.get(side)=='1'
        if key==PUMP:
            assert 'pump_station_defense_task_smart_reserved' in row['sim_avail']
        else:
            assert row['sim_avail']=='true'
        names[key]=re.search(r'<string id="st_'+key+r'_name">\s*<text>(.*?)</text>',xml)[1]
        access[key]={t:True for t in lab.BASES if row.get(t)=='1'}
    assert HOME in terrain
    return lab.catalog(game),lab.read_world(game),names,access

def setup(vm,inputs,cash=40000,seed=40000):
    facts,world,names,access=inputs
    s=lab.setup(vm,facts,world,True,True,True)
    g=vm.globals()
    h,i,x,b=g.lz_factions,g.lz_industry,g.lz_enterprise,g.lz_bazaar
    d=i.enable(s,seed,cash,96)
    for side in lab.BASES:
        i.plant(s,side,lab.POST if side==lab.SIDE else None)
    i.site(s,lab.POST,'raw',18,84,2)
    for key in (YARD,GAS):
        assert h.add_post(s,key,'perimeter',SITES[key][1],9,0,vm.table_from(access[key]))
    e=x.enable(s,25000,vm.table_from(dict(parts=6,binder=3,fuel=3,filter=3)))
    for key in SITES:
        x.register(s,key,32,lab.POST if key==PUMP else None)
    return s

def run(vm,inputs,mode):
    s=setup(vm,inputs)
    names=inputs[2]
    g=vm.globals()
    h,i,x,b=g.lz_factions,g.lz_industry,g.lz_enterprise,g.lz_bazaar
    d=s.industry
    e=d.enterprise
    assert x.key(s,HOME,True)
    initial=sim.balance(s)
    u=d.player
    def act(op,arg=None):
        return i.command(s,d.next_id,lab.SIDE,op,arg)
    def buy(k):
        q=b.quote(s,k,'buy')
        return bool(q and act('deal',q))
    if mode!='idle':
        assert act('join') and buy('parts') and buy('parts') and act('install',HOME)
    if mode=='upgraded':
        assert buy('parts') and buy('binder')
    empty=guarded=resale=0
    for hour in range(6,42*24+1,6):
        e.sites[PUMP].reserved=hour<=72
        assert h.advance(s,hour)
        empty+=6*(s.teams.csky.ammo==0)
        guarded+=6*(s.posts[lab.POST].owner==lab.SIDE and h.staffed(s,lab.POST))
        w=e.home
        if w and not u.busy:
            if w.box.ammo:
                assert act('collect','ammo')
            if u.ammo and mode!='basic':
                q=b.quote(s,'ammo','sell')
                if q and act('deal',q):
                    resale+=q.delta
            if mode=='upgraded' and w.level==1:
                if buy('binder'):
                    assert act('upgrade')
            elif w.wear==6 and not w.job:
                if not u.parts:
                    buy('parts')
                act('maintain')
            elif u.raw<2 and hour<42*24-12:
                act('gather',lab.POST)
            elif not w.job and hour<=42*24-12:
                act('contract','ammo')
        assert sim.balance(s)==initial
        assert all(0<=n<=12 for n in e.market.stock.values())
        assert all(a.made+a.stock==32 for a in e.sites.values())
        assert min([u.cash,e.market.cash]+[f.cash for f in s.teams.values()])>=0
    w=e.home
    return dict(mode=mode,empty=empty,guarded=guarded,cash=u.cash,
                batches=w.batches if w else 0,paid=w.paid if w else 0,
                leftover=u.ammo+(w.box.ammo if w else 0),resale=resale,
                sites={k:dict(name=names[k],made=v.made,stops=v.stops,repairs=v.repairs)
                       for k,v in e.sites.items()},special=sum(e.special.values()),
                trades=e.market.bought+e.market.sold,
                missed=sum(q.missed for q in s.squads.values()))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('game',type=Path)
    inputs=data(parser.parse_args().game)
    vm=engine()
    rows=[run(vm,inputs,mode) for mode in ('idle','basic','resell','upgraded')]
    lab.OUT.mkdir(exist_ok=True)
    (lab.OUT/'enterprise_runs.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf8')
    for row in rows:
        print(row)
    from enterprise_report import render
    render(vm,rows,lab.OUT/'enterprise.html')
